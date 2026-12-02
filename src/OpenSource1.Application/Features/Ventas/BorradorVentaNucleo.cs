/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Data;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.FacturasVenta.Borradores;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Ventas;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Ventas;

/// <summary>Creates a private draft inside the sale transaction, with no nested handler or commit.</summary>
public sealed class BorradorVentaNucleo(IUnitOfWork unit, IGeneradorNumeroDocumento numbering,
    IFacturaVentaBorradorDatos data, IRegistroMovimientosInventario inventory,
    IConversionUnidadMedidaService conversion, IDerivadorCuentas accounts, TimeProvider clock)
{
    public async Task<Result<Guid>> CrearAsync(VentaSolicitud request, CancellationToken ct)
    {
        if (!unit.HayTransaccionActiva) throw new InvalidOperationException("venta_transaction_required");
        var description = FacturaVentaBorradorReglas.Normalizar(request.Descripcion);
        if (FacturaVentaBorradorReglas.ValidarDescripcion(description) is { } invalid) return Result<Guid>.Fallo(invalid);
        var payer = request.ClienteFacturarAId ?? request.ClienteId;
        await data.BloquearSociosAsync([request.ClienteId, payer], ct);
        // Lock products before either draft/posting series. The fresh draft is private to this
        // transaction; subsequent locks in the posting core reacquire our own rows safely.
        await inventory.BloquearProductosAsync(request.Lineas.Select(p => p.ProductoId), ct);
        var snapshot = await FacturaVentaBorradorReglas.TomarSnapshotAsync(unit, request.ClienteId, payer, ct);
        if (snapshot.EsFallo) return Result<Guid>.Fallo(snapshot);
        var today = DateOnly.FromDateTime(clock.GetUtcNow().UtcDateTime);
        var registration = request.FechaRegistro ?? today;
        var document = request.FechaDocumento ?? registration;
        var due = await FacturaVentaBorradorReglas.CalcularVencimientoAsync(unit, document, snapshot.Valor.TerminoPagoId, ct);
        if (FacturaVentaBorradorReglas.ValidarFechas(registration, document, due) is { } dateError) return Result<Guid>.Fallo(dateError);
        var warehouse = await FacturaVentaBorradorReglas.ResolverAlmacenAsync(unit, request.AlmacenId, ct);
        if (warehouse.EsFallo) return Result<Guid>.Fallo(warehouse);
        var series = await numbering.NumerarBorradorAsync(TipoDocumentoSerie.BorradorFacturaVenta,
            TipoDocumentoSerie.FacturaVenta, null, null, today, ct);
        if (series.EsFallo) return Result<Guid>.Fallo(series);
        var draft = new FacturaVentaBorrador
        {
            Numero = series.Valor.Numero.Numero, SerieBorradorId = series.Valor.SerieBorradorId,
            SerieRegistroId = series.Valor.SerieRegistroId, NombreFacturacion = snapshot.Valor.NombreFacturacion,
            FechaRegistro = registration, FechaDocumento = document, FechaVencimiento = due,
            AlmacenId = warehouse.Valor, Estado = EstadoFacturaBorrador.Abierta,
            Moneda = SerieFacturaVentaIds.MonedaPorDefecto, Descripcion = description
        };
        snapshot.Valor.Aplicar(draft);
        await unit.Repository<FacturaVentaBorrador>().AddAsync(draft, ct);
        await unit.SaveChangesAsync(ct);
        for (var i = 0; i < request.Lineas.Count; i++)
        {
            var line = request.Lineas[i];
            var values = await LineaFacturaVentaBorradorReglas.ValidarYCalcularAsync(unit, conversion, accounts, draft,
                new LineaFacturaDatos(TipoLineaFactura.Producto, line.ProductoId, null, null, null, line.UnidadMedidaId,
                    line.Cantidad, null, line.DescuentoPorcentaje, null), ct);
            if (values.EsFallo) return Result<Guid>.Fallo(values);
            var entity = new LineaFacturaVentaBorrador { FacturaVentaBorradorId = draft.Id, NumeroLinea = (i + 1) * 10000 };
            values.Valor.Aplicar(entity);
            await unit.Repository<LineaFacturaVentaBorrador>().AddAsync(entity, ct);
        }
        await unit.SaveChangesAsync(ct);
        return Result<Guid>.Exito(draft.Id);
    }
}
