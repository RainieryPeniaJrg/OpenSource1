/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Application.Features.DiariosInventario.Lineas.Commands;
using OpenSource1.Application.Features.DiariosInventario.Lineas.Dtos;
using OpenSource1.Application.Features.DiariosInventario.Lotes;
using OpenSource1.Application.Services.Inventario;
using OpenSource1.Core.Common;
using OpenSource1.Core.Entities.Inventario;

namespace OpenSource1.Application.Features.DiariosInventario.Lineas.Handlers;

public sealed class CreateLineaDiarioCommandHandler(
    IUnitOfWork unitOfWork, ILoteDiarioBloqueoService loteBloqueo, IConversionUnidadMedidaService conversion)
    : IRequestHandler<CreateLineaDiarioCommand, Result<LineaDiarioResponse>>
{
    /// <summary>Tope de líneas por lote (brief 4.2): un lote es un borrador chico, no un libro.</summary>
    public const int MaximoLineasPorLote = 1000;

    public async Task<Result<LineaDiarioResponse>> Handle(CreateLineaDiarioCommand request, CancellationToken cancellationToken)
    {
        // Ronda de corrección 1: abre transacción y bloquea la FILA del lote (FOR UPDATE) ANTES de calcular
        // NumeroLinea y comprobar el tope de 1000. Sin esto, dos altas concurrentes del mismo lote pueden calcular el
        // mismo máximo y chocar con un 23505 confuso (en vez de un reintento limpio), o saltarse el tope leyendo el
        // mismo conteo antes de que la otra inserte. El lock es transaccional (se libera al confirmar/deshacer) y la
        // Task 4.3 reutiliza la misma fila para serializar el posteo contra altas/bajas de línea. Un fallo en
        // cualquier punto posterior sale del "await using" sin CommitAsync, lo que deshace todo (ninguna fila queda
        // a medio insertar) y libera el lock.
        await using var transaccion = await unitOfWork.BeginTransactionAsync(cancellationToken);

        var loteBloqueadoActual = await loteBloqueo.BloquearYObtenerEstadoAsync(request.LoteDiarioId, cancellationToken);
        if (loteBloqueadoActual is null)
        {
            return Result<LineaDiarioResponse>.Fallo(new Error(
                "diario_lote.no_encontrado", "No se encontró el lote de diario solicitado.", "LoteDiarioId"));
        }

        if (loteBloqueadoActual.Value)
        {
            return Result<LineaDiarioResponse>.Fallo(new Error(
                "diario.lote_bloqueado", "El lote está bloqueado.", "LoteDiarioId"));
        }

        var datos = new LineaDiarioDatos(
            request.LoteDiarioId, request.FechaRegistro, request.FechaDocumento, Normalizar(request.NumeroDocumento),
            request.TipoMovimiento, request.ProductoId, request.AlmacenId, request.AlmacenDestinoId, request.UnidadMedidaId,
            request.Cantidad, request.CostoUnitario, Normalizar(request.Descripcion));

        var calculo = await LineaDiarioReglas.ValidarYCalcularAsync(unitOfWork, conversion, datos, cancellationToken);
        if (!calculo.TryObtenerValor(out var valor))
        {
            return Result<LineaDiarioResponse>.Fallo(calculo);
        }

        var lineasRepo = unitOfWork.Repository<LineaDiario>();
        var lineasDelLote = await lineasRepo.ListAsync(x => x.LoteDiarioId == request.LoteDiarioId, cancellationToken);
        if (lineasDelLote.Count >= MaximoLineasPorLote)
        {
            return Result<LineaDiarioResponse>.Fallo(new Error(
                "diario.lote_limite_lineas", $"El lote ya tiene el máximo de {MaximoLineasPorLote} líneas.", "LoteDiarioId"));
        }

        var numeroLinea = (lineasDelLote.Count == 0 ? 0 : lineasDelLote.Max(x => x.NumeroLinea)) + 10000;

        var entity = new LineaDiario
        {
            LoteDiarioId = request.LoteDiarioId,
            NumeroLinea = numeroLinea,
            FechaRegistro = request.FechaRegistro,
            FechaDocumento = request.FechaDocumento,
            NumeroDocumento = datos.NumeroDocumento,
            TipoMovimiento = request.TipoMovimiento,
            ProductoId = request.ProductoId,
            AlmacenId = request.AlmacenId,
            AlmacenDestinoId = request.AlmacenDestinoId,
            UnidadMedidaId = request.UnidadMedidaId,
            CantidadPorUnidadMedida = valor.CantidadPorUnidadMedida,
            Cantidad = request.Cantidad,
            CostoUnitario = request.CostoUnitario,
            ImporteCosto = valor.ImporteCosto,
            Descripcion = datos.Descripcion
        };

        await lineasRepo.AddAsync(entity, cancellationToken);
        await unitOfWork.CommitAsync(cancellationToken);

        return Result<LineaDiarioResponse>.Exito(ToResponse(entity, valor, lineasRepo.ObtenerVersionActual(entity)));
    }

    public static LineaDiarioResponse ToResponse(LineaDiario x, LineaDiarioCalculo datos, long xmin) => new()
    {
        Id = x.Id,
        LoteDiarioId = x.LoteDiarioId,
        NumeroLinea = x.NumeroLinea,
        FechaRegistro = x.FechaRegistro,
        FechaDocumento = x.FechaDocumento,
        NumeroDocumento = x.NumeroDocumento,
        TipoMovimiento = x.TipoMovimiento,
        ProductoId = x.ProductoId,
        ProductoCodigo = datos.ProductoCodigo,
        ProductoNombre = datos.ProductoNombre,
        AlmacenId = x.AlmacenId,
        AlmacenCodigo = datos.AlmacenCodigo,
        AlmacenDestinoId = x.AlmacenDestinoId,
        AlmacenDestinoCodigo = datos.AlmacenDestinoCodigo,
        UnidadMedidaId = x.UnidadMedidaId,
        UnidadMedidaCodigo = datos.UnidadMedidaCodigo,
        CantidadPorUnidadMedida = x.CantidadPorUnidadMedida,
        Cantidad = x.Cantidad,
        CostoUnitario = x.CostoUnitario,
        ImporteCosto = x.ImporteCosto,
        Descripcion = x.Descripcion,
        Xmin = xmin,
        CreatedAtUtc = x.CreatedAtUtc.UtcDateTime,
        UpdatedAtUtc = x.UpdatedAtUtc?.UtcDateTime,
        CreatedBy = x.CreatedBy,
        UpdatedBy = x.UpdatedBy
    };

    internal static string? Normalizar(string? valor) => string.IsNullOrWhiteSpace(valor) ? null : valor.Trim();
}
