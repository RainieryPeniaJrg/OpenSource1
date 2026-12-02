/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.FacturasVenta.Posteo;

/// <summary>
/// Posteo de un borrador de factura de venta (spec 6.5, Task 6.4). Es un <see cref="IRequest{TResponse}"/> y NO un
/// <c>ICommand</c> a propósito (mismo criterio que <c>PostearLoteDiarioCommand</c>): el handler abre y confirma él mismo UNA
/// transacción de <c>IUnitOfWork</c> que engloba el documento legal, el inventario, el libro de clientes, el asiento contable y
/// el borrado del borrador, y lanza <see cref="InvalidOperationException"/> si ya hay una transacción activa.
/// <para>Se puede postear un borrador Abierta o Liberada: liberar es un paso opcional de revisión, no un requisito.</para>
/// </summary>
public sealed record PostearFacturaVentaCommand(Guid FacturaVentaBorradorId) : IRequest<Result<ResultadoPosteoFactura>>;

/// <summary>
/// Resultado del posteo: número de la factura, su total, el número del registro contable (null en una factura de total 0) y, si la
/// línea de la serie alcanzó su número de aviso, la advertencia (spec no-series).
/// </summary>
public sealed record ResultadoPosteoFactura(string Numero, decimal ImporteTotal, string? RegistroContable, string? AvisoNumeracion = null);
