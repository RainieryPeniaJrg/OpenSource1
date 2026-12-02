/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.FacturasVenta.Borradores.Commands;
using OpenSource1.Application.Features.FacturasVenta.Borradores.Dtos;
using OpenSource1.Application.Services.Contabilidad;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Ventas;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.FacturasVenta.Borradores.Handlers;

/// <summary>
/// Alta de una línea. Mismo esquema que <c>CreateLineaDiarioCommandHandler</c>: transacción + <c>FOR UPDATE</c> del borrador
/// ANTES de calcular <c>NumeroLinea</c> (máximo + 10000) y comprobar el tope, para que dos altas concurrentes se serialicen.
/// El borrador viene de la RUTA: inexistente -&gt; 404; liberado -&gt; 400 <c>factura.liberada</c>.
/// </summary>
public sealed class CreateLineaFacturaVentaBorradorCommandHandler(
    IUnitOfWork unitOfWork,
    IFacturaVentaBorradorBloqueoService bloqueo,
    IConversionUnidadMedidaService conversion,
    IDerivadorCuentas derivador,
    ILineaFacturaVentaBorradorReadRepository readRepository)
    : IRequestHandler<CreateLineaFacturaVentaBorradorCommand, Result<LineaFacturaVentaBorradorResponse>>
{
    /// <summary>Tope de líneas por borrador (mismo criterio que los lotes de diario).</summary>
    public const int MaximoLineasPorBorrador = 1000;

    public async Task<Result<LineaFacturaVentaBorradorResponse>> Handle(
        CreateLineaFacturaVentaBorradorCommand request, CancellationToken cancellationToken)
    {
        await using var transaccion = await unitOfWork.BeginTransactionAsync(cancellationToken);

        var estado = await bloqueo.BloquearYObtenerEstadoAsync(request.FacturaVentaBorradorId, cancellationToken);
        if (estado is null)
        {
            return Result<LineaFacturaVentaBorradorResponse>.Fallo(
                FacturaVentaBorradorErrores.BorradorNoEncontrado("FacturaVentaBorradorId"));
        }

        if (estado == EstadoFacturaBorrador.Posteada)
        {
            return Result<LineaFacturaVentaBorradorResponse>.Fallo(FacturaVentaBorradorErrores.Posteada("FacturaVentaBorradorId"));
        }

        if (estado == EstadoFacturaBorrador.Liberada)
        {
            return Result<LineaFacturaVentaBorradorResponse>.Fallo(FacturaVentaBorradorErrores.Liberada("FacturaVentaBorradorId"));
        }

        var cabecera = await unitOfWork.Repository<FacturaVentaBorrador>().FirstOrDefaultAsync(
            x => x.Id == request.FacturaVentaBorradorId, cancellationToken: cancellationToken);

        var datos = new LineaFacturaDatos(
            request.Tipo, request.ProductoId, request.CuentaContableId, request.Descripcion, request.AlmacenId, request.UnidadMedidaId,
            request.Cantidad, request.PrecioUnitario, request.PorcentajeDescuentoLinea, request.GrupoIvaProductoId);
        var calculo = await LineaFacturaVentaBorradorReglas.ValidarYCalcularAsync(
            unitOfWork, conversion, derivador, cabecera!, datos, cancellationToken);
        if (!calculo.TryObtenerValor(out var valores))
        {
            return Result<LineaFacturaVentaBorradorResponse>.Fallo(calculo);
        }

        var lineasRepo = unitOfWork.Repository<LineaFacturaVentaBorrador>();
        var lineas = await lineasRepo.ListAsync(x => x.FacturaVentaBorradorId == request.FacturaVentaBorradorId, cancellationToken);
        if (lineas.Count >= MaximoLineasPorBorrador)
        {
            return Result<LineaFacturaVentaBorradorResponse>.Fallo(new Error(
                "factura.limite_lineas", $"El borrador ya tiene el máximo de {MaximoLineasPorBorrador} líneas.", "FacturaVentaBorradorId"));
        }

        var entity = new LineaFacturaVentaBorrador
        {
            FacturaVentaBorradorId = request.FacturaVentaBorradorId,
            NumeroLinea = (lineas.Count == 0 ? 0 : lineas.Max(x => x.NumeroLinea)) + 10000
        };
        valores.Aplicar(entity);

        await lineasRepo.AddAsync(entity, cancellationToken);
        await unitOfWork.CommitAsync(cancellationToken);

        return Result<LineaFacturaVentaBorradorResponse>.Exito((await readRepository.GetByIdAsync(entity.Id, cancellationToken))!);
    }
}
