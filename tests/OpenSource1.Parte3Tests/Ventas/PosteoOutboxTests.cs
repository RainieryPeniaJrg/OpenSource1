/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using MediatR;
using Microsoft.Extensions.DependencyInjection;
using Npgsql;
using System.Text.Json;
using OpenSource1.Application.Features.FacturasVenta.Borradores.Commands;
using OpenSource1.Application.Features.FacturasVenta.Posteo;
using OpenSource1.Application.Integration.Contracts;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Infrastructure.Integration;
using OpenSource1.Parte3Tests.TestInfrastructure;
using Microsoft.EntityFrameworkCore;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Core.Entities;
using OpenSource1.Core.Entities.Contabilidad;

namespace OpenSource1.Parte3Tests.Ventas;

[Collection(Parte3Collection.Name)]
public sealed class PosteoOutboxTests(Parte3Fixture fixture)
{
    internal static async Task<T> Send<T>(Parte3Database lab, IRequest<T> request)
    {
        await using var scope = lab.Services.CreateAsyncScope();
        return await scope.ServiceProvider.GetRequiredService<ISender>().Send(request);
    }

    internal static async Task<Guid> Draft(Parte3Database lab, decimal quantity = 2, decimal discount = 0, Guid? payer = null)
    {
        var draft = await Send(lab, new CreateFacturaVentaBorradorCommand(SeedManifest.Client, payer, null, null, null, null, "Synthetic Parte3 sale"));
        Assert.True(draft.EsExito, string.Join(',', draft.Errores));
        var line = await Send(lab, new CreateLineaFacturaVentaBorradorCommand(draft.Valor.Id, TipoLineaFactura.Producto,
            SeedManifest.Product, null, null, null, null, quantity, null, discount, null));
        Assert.True(line.EsExito, string.Join(',', line.Errores));
        return draft.Valor.Id;
    }

    [Fact]
    public async Task PosteoUi_ConfirmaFacturaYUnOutboxEnMismoCommit()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await lab.SeedAsync();
        var draft = await Draft(lab);
        var sale = await Send(lab, new PostearFacturaVentaCommand(draft));
        Assert.True(sale.EsExito);
        Assert.Equal(236m, sale.Valor.ImporteTotal);
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        var payload = Assert.Single(await connection.QueryAsync<string>("SELECT \"Payload\"::text FROM \"IntegrationOutbox\""));
        var message = JsonSerializer.Deserialize<VentaRealizadaV1>(payload, OutboxStore.Json)!;
        Assert.Equal(draft, message.VentaId);
        Assert.Equal(sale.Valor.Numero, message.FacturaId);
        Assert.Equal(SeedManifest.Client, message.ClienteId);
        Assert.Equal(SeedManifest.Client, message.ClienteFacturarAId);
        Assert.Equal(236m, message.Total);
        Assert.Equal("DOP", message.Moneda);
        Assert.Equal(1, message.SchemaVersion);
        Assert.Equal("VentaRealizada", message.EventType);
        Assert.NotEqual(Guid.Empty, message.EventId);
        Assert.Equal(98m, await connection.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
        Assert.Equal(236m, await connection.ExecuteScalarAsync<decimal>("SELECT sum(\"ImporteOriginal\") FROM \"MovimientosCliente\""));
        Assert.Equal(1, await connection.ExecuteScalarAsync<int>("SELECT count(*) FROM \"FacturasVenta\""));
        Assert.Equal(1, await connection.ExecuteScalarAsync<int>("SELECT count(*) FROM \"IntegrationOutbox\" WHERE \"PublishedAtUtc\" IS NULL"));
    }

    [Fact]
    public async Task FalloAlInsertarOutbox_DeshaceFacturaStockCxCAsientoYNumero()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await lab.SeedAsync();
        var draft = await Draft(lab);
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        await connection.ExecuteAsync("""
            CREATE FUNCTION lab_reject_outbox() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Lab outbox refusal'; END $$;
            CREATE TRIGGER lab_reject_outbox BEFORE INSERT ON "IntegrationOutbox"
            FOR EACH ROW EXECUTE FUNCTION lab_reject_outbox();
            """);
        var before = await Snapshot(connection);
        await Assert.ThrowsAsync<PostgresException>(() => Send(lab, new PostearFacturaVentaCommand(draft)));
        Assert.Equal(before, await Snapshot(connection));
        Assert.Equal((int)EstadoFacturaBorrador.Abierta, await connection.ExecuteScalarAsync<int>(
            "SELECT \"Estado\" FROM \"FacturasVentaBorrador\" WHERE \"Id\"=@draft", new { draft }));
    }

    [Fact]
    public async Task RollbackVenta_NoPublicaEvento()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await lab.SeedAsync();
        var draft = await Draft(lab, 101);
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        var before = await Snapshot(connection);
        var failed = await Send(lab, new PostearFacturaVentaCommand(draft));
        Assert.True(failed.EsFallo);
        Assert.Equal(before, await Snapshot(connection));
    }

    [Fact]
    public async Task TotalCero_ConservaReglaAnteriorYEmiteVentaCompleta()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await lab.SeedAsync();
        var draft = await Draft(lab, discount: 100);
        var result = await Send(lab, new PostearFacturaVentaCommand(draft));
        Assert.True(result.EsExito);
        Assert.Equal(0, result.Valor.ImporteTotal);
        Assert.Null(result.Valor.RegistroContable);
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        Assert.Equal(0, await connection.ExecuteScalarAsync<int>("SELECT count(*) FROM \"MovimientosCliente\""));
        Assert.Equal(0, await connection.ExecuteScalarAsync<int>("SELECT count(*) FROM \"RegistrosContables\""));
        Assert.Equal(98m, await connection.ExecuteScalarAsync<decimal>("SELECT sum(\"Cantidad\") FROM \"MovimientosProducto\""));
        var payload = Assert.Single(await connection.QueryAsync<string>("SELECT \"Payload\"::text FROM \"IntegrationOutbox\""));
        Assert.Equal(0m, JsonSerializer.Deserialize<VentaRealizadaV1>(payload, OutboxStore.Json)!.Total);
    }

    [Fact]
    public async Task Nucleo_ExigeTransaccion_YNoConfirmaLaTransaccionDelLlamador()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await lab.SeedAsync();
        var draft = await Draft(lab);
        await using var read = new NpgsqlConnection(lab.AppConnection);
        var before = await Snapshot(read);
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var core = scope.ServiceProvider.GetRequiredService<PosteoFacturaVentaNucleo>();
            await Assert.ThrowsAsync<InvalidOperationException>(() => core.EjecutarAsync(draft, "lab", CancellationToken.None));
            var unit = scope.ServiceProvider.GetRequiredService<IUnitOfWork>();
            await using var tx = await unit.BeginTransactionAsync();
            var result = await core.EjecutarAsync(draft, "lab", CancellationToken.None);
            Assert.True(result.EsExito);
            Assert.True(unit.HayTransaccionActiva);
            Assert.Equal(before, await Snapshot(read));
        }
        Assert.Equal(before, await Snapshot(read));
    }

    [Fact]
    public async Task FacturarADistinto_EventoDistingueClientes_YCxCPerteneceAlDestinatario()
    {
        await using var lab = new Parte3Database(fixture);
        await lab.MigrateAsync();
        await lab.SeedAsync();
        Guid payer;
        await using (var scope = lab.Services.CreateAsyncScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            var entity = new SocioNegocio { Codigo = "AX-PAYER", NombreComercial = "Destinatario demo",
                GrupoNegocioId = GrupoContableIds.NegocioNacional, GrupoIvaNegocioId = GrupoContableIds.IvaNegocioItbis18,
                GrupoClienteContableId = GrupoContableIds.ClienteContableGeneral };
            db.Add(entity);
            await db.SaveChangesAsync();
            payer = entity.Id;
        }
        var draft = await Draft(lab, payer: payer);
        var result = await Send(lab, new PostearFacturaVentaCommand(draft));
        Assert.True(result.EsExito);
        await using var connection = new NpgsqlConnection(lab.AppConnection);
        var payload = Assert.Single(await connection.QueryAsync<string>("SELECT \"Payload\"::text FROM \"IntegrationOutbox\""));
        var message = JsonSerializer.Deserialize<VentaRealizadaV1>(payload, OutboxStore.Json)!;
        Assert.Equal(SeedManifest.Client, message.ClienteId);
        Assert.Equal(payer, message.ClienteFacturarAId);
        var receivable = Assert.Single(await connection.QueryAsync<Guid>("SELECT \"SocioNegocioId\" FROM \"MovimientosCliente\""));
        Assert.Equal(payer, receivable);
    }

    private static Task<string> Snapshot(NpgsqlConnection connection) => connection.ExecuteScalarAsync<string>("""
        SELECT json_build_object(
            'invoice',(SELECT count(*) FROM "FacturasVenta"),
            'outbox',(SELECT count(*) FROM "IntegrationOutbox"),
            'inventory',(SELECT sum("Cantidad") FROM "MovimientosProducto"),
            'inventory_rows',(SELECT count(*) FROM "MovimientosProducto"),
            'value_rows',(SELECT count(*) FROM "MovimientosValor"),
            'receivable',(SELECT count(*) FROM "MovimientosCliente"),
            'accounting',(SELECT count(*) FROM "MovimientosContables"),
            'registers',(SELECT count(*) FROM "RegistrosContables"),
            'numbers',(SELECT string_agg("UltimoNumeroUsado",',' ORDER BY "Id") FROM "LineasSerie")
        )::text
        """)!;
}
