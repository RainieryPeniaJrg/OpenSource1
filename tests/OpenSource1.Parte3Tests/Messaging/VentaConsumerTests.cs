/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Contracts;
using OpenSource1.Parte3Tests.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Consumption;

[Collection(Parte3Collection.Name)]
public sealed class VentaConsumerTests(Parte3Fixture fixture)
{
    private static async Task<ProcessingOutcome> Process(Parte3Database lab, VentaRealizadaV1 message)
    {
        await using var scope = lab.Services.CreateAsyncScope();
        var processor = scope.ServiceProvider.GetService<IVentaEventProcessor>();
        Assert.NotNull(processor);
        return await processor.ProcessAsync(message, CancellationToken.None);
    }

    [Fact]
    public async Task DuplicadoConcurrente_UnaInboxUnaNotificacion_ConDatosCongelados()
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync();
        var message = OutboxStoreTests.Message();
        var outcomes = await Task.WhenAll(Process(lab, message), Process(lab, message));
        Assert.Equal(new[] { ProcessingOutcome.Processed, ProcessingOutcome.Duplicate }, outcomes.Order());
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVenta\""));
        Assert.Equal(message.ClienteFacturarAId, await read.ExecuteScalarAsync<Guid>("SELECT \"ClienteFacturarAId\" FROM \"NotificacionesVenta\""));
        Assert.Equal(118m, await read.ExecuteScalarAsync<decimal>("SELECT \"Total\" FROM \"NotificacionesVenta\""));
        Assert.Equal(ProcessingOutcome.Duplicate, await Process(lab, message));
        await Assert.ThrowsAsync<VentaEventInvalidException>(() => Process(lab, message with { Total = 119 }));
        Assert.Equal(118m, await read.ExecuteScalarAsync<decimal>("SELECT \"Total\" FROM \"NotificacionesVenta\""));
    }

    [Fact]
    public async Task FalloAntesCommit_RollbackInboxYEfecto_YRedeliveryCompleta()
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync();
        await using var read = new NpgsqlConnection(lab.AppConnection);
        await read.ExecuteAsync("""
            CREATE FUNCTION lab_reject_effect() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'synthetic_effect_refused'; END $$;
            CREATE TRIGGER lab_effect_failure BEFORE INSERT ON "NotificacionesVenta"
            FOR EACH ROW EXECUTE FUNCTION lab_reject_effect();
            """);
        var message = OutboxStoreTests.Message();
        await Assert.ThrowsAsync<PostgresException>(() => Process(lab, message));
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\""));
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVenta\""));
        await read.ExecuteAsync("DROP TRIGGER lab_effect_failure ON \"NotificacionesVenta\"");
        Assert.Equal(ProcessingOutcome.Processed, await Process(lab, message));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\""));
        Assert.Equal(1, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVenta\""));
    }

    [Theory]
    [InlineData(0)]
    [InlineData(2)]
    public async Task VersionNoSoportada_NoEscribeInboxNiNotificacion(int version)
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync();
        await Assert.ThrowsAsync<VentaEventInvalidException>(() => Process(lab, OutboxStoreTests.Message() with { SchemaVersion = version }));
        await using var read = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationInbox\""));
        Assert.Equal(0, await read.ExecuteScalarAsync<int>("SELECT count(*) FROM \"NotificacionesVenta\""));
    }
}
