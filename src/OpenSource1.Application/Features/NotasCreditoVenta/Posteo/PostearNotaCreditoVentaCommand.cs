/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.NotasCreditoVenta.Posteo;

/// <summary>
/// Posteo de un borrador de nota de crédito de venta (Task 8.6). <see cref="IRequest{TResponse}"/> y no <c>ICommand</c> (mismo
/// criterio que <c>PostearFacturaVentaCommand</c>): el handler abre y confirma él mismo UNA transacción que engloba el documento
/// legal, la devolución de inventario, el libro de clientes (con la aplicación a la factura), el asiento y el paso del borrador a Posteada,
/// y lanza <see cref="InvalidOperationException"/> si ya hay una transacción activa.
/// </summary>
public sealed record PostearNotaCreditoVentaCommand(Guid NotaCreditoVentaBorradorId) : IRequest<Result<ResultadoPosteoNotaCredito>>;

/// <summary>
/// Resultado del posteo: número de la nota, su total, lo aplicado automáticamente a la factura (0 si la factura ya estaba pagada del
/// todo: la nota queda como saldo a favor), el número del registro contable (null en una nota de total 0) y, si la línea de la serie
/// alcanzó su número de aviso, la advertencia (spec no-series).
/// </summary>
public sealed record ResultadoPosteoNotaCredito(
    string Numero, decimal ImporteTotal, decimal ImporteAplicado, string? RegistroContable, string? AvisoNumeracion = null);
