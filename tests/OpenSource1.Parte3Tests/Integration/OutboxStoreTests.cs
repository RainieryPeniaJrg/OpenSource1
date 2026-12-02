/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Integration.Contracts;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Integration;

[Collection(Parte3Collection.Name)]
public sealed class OutboxStoreTests(Parte3Fixture fixture)
{
    internal static VentaRealizadaV1 Message(Guid? sale = null) => new(Guid.NewGuid(), 1, "VentaRealizada", sale ?? Guid.NewGuid(),
        "FV00000001", Guid.NewGuid(), Guid.NewGuid(), DateTimeOffset.UtcNow, new DateOnly(2026, 11, 13), 118m, "DOP", "lab-correlation");

    [Fact]
    public async Task VentaOutbox_ExigeTransaccion_YRollbackNoDejaEvento()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var store = new OutboxStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System);
            await Assert.ThrowsAsync<InvalidOperationException>(() => store.EnqueueAsync(Message(), CancellationToken.None));
            var unit = scope.ServiceProvider.GetRequiredService<IUnitOfWork>();
            await using var tx = await unit.BeginTransactionAsync();
            await store.EnqueueAsync(Message(), CancellationToken.None);
        }
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\""));
    }

    [Fact]
    public async Task UnicidadVentaTipoVersion_RechazaOtroEventIdSinDuplicarVenta()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        var message = Message();
        await using var scope = lab.Services.CreateAsyncScope();
        var unit = scope.ServiceProvider.GetRequiredService<IUnitOfWork>();
        var store = new OutboxStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System);
        await using var tx = await unit.BeginTransactionAsync();
        await store.EnqueueAsync(message, CancellationToken.None);
        var error = await Assert.ThrowsAsync<PostgresException>(() => store.EnqueueAsync(message with { EventId = Guid.NewGuid() }, CancellationToken.None));
        Assert.Equal(PostgresErrorCodes.UniqueViolation, error.SqlState);
    }

    [Fact]
    public async Task ClaimsConcurrentes_LeaseExpiradoRecuperaMismoEventId_YDueñoAnteriorNoPuedeConfirmar()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        var message = Message();
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var unit = scope.ServiceProvider.GetRequiredService<IUnitOfWork>();
            await using var tx = await unit.BeginTransactionAsync();
            await new OutboxStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System).EnqueueAsync(message, CancellationToken.None);
            await unit.CommitAsync();
        }
        var clock = new Clock(DateTimeOffset.UtcNow.AddSeconds(1));
        async Task<IReadOnlyList<OutboxItem>> Claim(string owner)
        {
            await using var scope = lab.Services.CreateAsyncScope();
            return await new OutboxStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), clock)
                .ClaimAsync(10, owner, TimeSpan.FromSeconds(20), CancellationToken.None);
        }
        var concurrent = await Task.WhenAll(Claim("owner-a"), Claim("owner-b"));
        var first = Assert.Single(concurrent.SelectMany(p => p));
        Assert.Equal(message.EventId, first.Id);
        var oldOwner = concurrent[0].Count == 1 ? "owner-a" : "owner-b";
        clock.Now = clock.Now.AddSeconds(21);
        var recovered = Assert.Single(await Claim("recovered"));
        Assert.Equal(first.Id, recovered.Id);
        Assert.Equal(first.Message, recovered.Message);
        Assert.Equal(2, recovered.Attempts);
        await using var finish = lab.Services.CreateAsyncScope();
        var store = new OutboxStore(finish.ServiceProvider.GetRequiredService<IDbSession>(), clock);
        await Assert.ThrowsAsync<InvalidOperationException>(() => store.MarkPublishedAsync(first.Id, oldOwner, CancellationToken.None));
        await store.MarkPublishedAsync(first.Id, "recovered", CancellationToken.None);
        Assert.Empty(await Claim("after"));
    }

    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = now;
        public override DateTimeOffset GetUtcNow() => Now;
    }

    [Fact]
    public async Task Reprogramar_RespetaFechaYErrorClasificado_SinPerderPayloadNiAceptarDueñoAjeno()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        var message = Message();
        await using (var write = lab.Services.CreateAsyncScope())
        {
            var unit = write.ServiceProvider.GetRequiredService<IUnitOfWork>();
            await using var tx = await unit.BeginTransactionAsync();
            await new OutboxStore(write.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System).EnqueueAsync(message, CancellationToken.None);
            await unit.CommitAsync();
        }
        var clock = new Clock(DateTimeOffset.UtcNow.AddSeconds(1));
        await using var scope = lab.Services.CreateAsyncScope();
        var store = new OutboxStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), clock);
        Assert.Single(await store.ClaimAsync(1, "owner", TimeSpan.FromMinutes(1), CancellationToken.None));
        await Assert.ThrowsAsync<InvalidOperationException>(() => store.RescheduleAsync(message.EventId, "foreign", clock.Now.AddSeconds(10), "publisher_unavailable", CancellationToken.None));
        await Assert.ThrowsAsync<ArgumentException>(() => store.RescheduleAsync(message.EventId, "owner", clock.Now.AddSeconds(10), "Host=private;Password=synthetic", CancellationToken.None));
        await store.RescheduleAsync(message.EventId, "owner", clock.Now.AddSeconds(10), "publisher_unavailable", CancellationToken.None);
        Assert.Empty(await store.ClaimAsync(1, "next", TimeSpan.FromMinutes(1), CancellationToken.None));
        clock.Now = clock.Now.AddSeconds(10);
        var claimed = Assert.Single(await store.ClaimAsync(1, "next", TimeSpan.FromMinutes(1), CancellationToken.None));
        Assert.Equal(message, claimed.Message);
        Assert.Equal(2, claimed.Attempts);
    }
}
