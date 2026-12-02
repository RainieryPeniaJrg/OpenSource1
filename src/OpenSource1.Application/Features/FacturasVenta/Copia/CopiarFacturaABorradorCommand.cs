/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.FacturasVenta.Copia;

/// <summary>
/// Crea un borrador nuevo a partir de una factura POSTEADA (spec no-series): número de la serie de borradores configurada, fecha de
/// hoy y serie de registro configurada; cabecera con el cliente, el facturar-a, el almacén, la moneda y la descripción de la factura, y
/// el nombre, el término de pago y los grupos ACTUALES del cliente; líneas (producto, cuenta contable y comentario) con producto o
/// cuenta, unidad, cantidad, precio y descuento. Una línea que ya no pasa la validación actual (producto borrado o bloqueado…) se omite
/// con aviso; un almacén de la factura que ya no vale se sustituye por el predeterminado con aviso, y el almacén propio de una línea
/// que ya no vale, por el de la cabecera del borrador con aviso (la línea se conserva); un cliente bloqueado (cualquier bloqueo) o
/// borrado impide la copia. Atómico.
/// </summary>
public sealed record CopiarFacturaABorradorCommand(string FacturaVentaNumero) : IRequest<Result<CopiaFacturaResponse>>;

/// <summary>Borrador creado y avisos (líneas omitidas, almacén sustituido). Vacío = copia completa.</summary>
public sealed record CopiaFacturaResponse(Guid BorradorId, string Numero, IReadOnlyList<string> Avisos);
