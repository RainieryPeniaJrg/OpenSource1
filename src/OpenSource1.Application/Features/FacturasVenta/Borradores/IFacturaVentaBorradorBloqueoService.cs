/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.FacturasVenta.Borradores;

/// <summary>
/// Bloqueo transaccional (<c>SELECT ... FOR UPDATE</c>) de la fila de un borrador de factura, análogo a
/// <c>ILoteDiarioBloqueoService</c>: serializa el alta/modificación/borrado de líneas, la modificación de cabecera,
/// liberar/reabrir y el borrado del borrador (y el posteo de la Task 6.4). Sin él, dos altas concurrentes calcularían el
/// mismo <c>NumeroLinea</c>, o una línea podría colarse en un borrador que otra transacción está liberando o borrando.
/// </summary>
public interface IFacturaVentaBorradorBloqueoService
{
    /// <summary>
    /// Requiere una transacción activa (lanza <see cref="InvalidOperationException"/> si no la hay). Devuelve
    /// <see langword="null"/> si el borrador no existe (o está borrado lógicamente); si existe, su <c>Estado</c> vigente, con la
    /// fila ya bloqueada hasta el commit/rollback.
    /// </summary>
    Task<EstadoFacturaBorrador?> BloquearYObtenerEstadoAsync(Guid facturaVentaBorradorId, CancellationToken cancellationToken = default);
}
