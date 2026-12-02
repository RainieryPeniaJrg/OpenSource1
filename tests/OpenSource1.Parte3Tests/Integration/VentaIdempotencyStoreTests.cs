/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using Dapper;
using System.Text.Json;
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Integration;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Integration;

[Collection(Parte3Collection.Name)]
public sealed class VentaIdempotencyStoreTests(Parte3Fixture fixture)
{
    [Fact]
    public void HashNormalizado_IgnoraOrdenDePropiedadesYEscalaDecimal_PeroConservaOrdenDeLineas()
    {
        using var one = JsonDocument.Parse("""{"cliente":"a","lineas":[{"producto":"x","cantidad":1.00},{"producto":"y","cantidad":2}]}""");
        using var same = JsonDocument.Parse("""{"lineas":[{"cantidad":1,"producto":"x"},{"cantidad":2.0,"producto":"y"}],"cliente":"a"}""");
        using var swapped = JsonDocument.Parse("""{"cliente":"a","lineas":[{"producto":"y","cantidad":2},{"producto":"x","cantidad":1}]}""");
        Assert.Equal(VentaRequestHash.Compute(one.RootElement), VentaRequestHash.Compute(same.RootElement));
        Assert.NotEqual(VentaRequestHash.Compute(one.RootElement), VentaRequestHash.Compute(swapped.RootElement));
    }

    [Fact]
    public async Task Reserva_ExigeTransaccion_YRollbackLiberaClave()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var store = new VentaIdempotencyStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System);
            await Assert.ThrowsAsync<InvalidOperationException>(() => store.ReserveAsync("actor", "venta", "key", new string('a',64), CancellationToken.None));
            await using var tx = await scope.ServiceProvider.GetRequiredService<IUnitOfWork>().BeginTransactionAsync();
            Assert.False((await store.ReserveAsync("actor", "venta", "key", new string('a',64), CancellationToken.None)).Conflict);
        }
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(0, await connection.ExecuteScalarAsync<int>("SELECT count(*) FROM \"VentaIdempotency\""));
    }

    [Fact]
    public async Task MismaClave_ReplayExacto_OtroHashConflicto_OtroActorAislado()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        var hash = new string('a',64);
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var unit = scope.ServiceProvider.GetRequiredService<IUnitOfWork>();
            await using var tx = await unit.BeginTransactionAsync();
            var store = new VentaIdempotencyStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System);
            Assert.False((await store.ReserveAsync("actor", "venta", "key", hash, CancellationToken.None)).Conflict);
            await store.CompleteAsync("actor", "venta", "key", Guid.NewGuid(), 201, "{\"facturaId\":\"FV1\"}", "/api/facturas/FV1", CancellationToken.None);
            await unit.CommitAsync();
        }
        await using var next = lab.Services.CreateAsyncScope();
        await using var transaction = await next.ServiceProvider.GetRequiredService<IUnitOfWork>().BeginTransactionAsync();
        var replay = new VentaIdempotencyStore(next.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System);
        var result = await replay.ReserveAsync("actor", "venta", "key", hash, CancellationToken.None);
        Assert.Equal(201, result.StatusCode);
        Assert.Equal("{\"facturaId\":\"FV1\"}", result.Body);
        Assert.Equal("/api/facturas/FV1", result.Location);
        Assert.True((await replay.ReserveAsync("actor", "venta", "key", new string('b',64), CancellationToken.None)).Conflict);
        var other = await replay.ReserveAsync("other-actor", "venta", "key", new string('b',64), CancellationToken.None);
        Assert.False(other.Conflict);
        Assert.Null(other.StatusCode);
    }

    [Fact]
    public async Task DosReservasConcurrentes_SegundaLeeRespuestaConfirmada_SinDuplicarFila()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await using var first = lab.Services.CreateAsyncScope();
        var unit = first.ServiceProvider.GetRequiredService<IUnitOfWork>();
        await using var transaction = await unit.BeginTransactionAsync();
        var store = new VentaIdempotencyStore(first.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System);
        var hash = new string('a',64);
        await store.ReserveAsync("actor", "venta", "concurrent", hash, CancellationToken.None);
        var started = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        async Task<IdempotencyReservation> Second()
        {
            await using var scope = lab.Services.CreateAsyncScope();
            await using var tx = await scope.ServiceProvider.GetRequiredService<IUnitOfWork>().BeginTransactionAsync();
            started.SetResult();
            return await new VentaIdempotencyStore(scope.ServiceProvider.GetRequiredService<IDbSession>(), TimeProvider.System)
                .ReserveAsync("actor", "venta", "concurrent", hash, CancellationToken.None);
        }
        var second = Second();
        await started.Task;
        await store.CompleteAsync("actor", "venta", "concurrent", Guid.NewGuid(), 201, "{\"facturaId\":\"FV1\"}", "/api/facturas/FV1", CancellationToken.None);
        await unit.CommitAsync();
        var result = await second.WaitAsync(TimeSpan.FromSeconds(15));
        Assert.Equal(201, result.StatusCode);
        Assert.Equal("{\"facturaId\":\"FV1\"}", result.Body);
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await connection.ExecuteScalarAsync<int>("SELECT count(*) FROM \"VentaIdempotency\""));
    }
}
