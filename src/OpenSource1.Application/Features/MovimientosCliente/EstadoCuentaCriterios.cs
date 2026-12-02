/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.MovimientosCliente;

/// <summary>
/// Filtros de <c>GET api/clientes/estado-cuenta</c> (Task 7.3). <see cref="FechaCorte"/> incluida (el handler la fija a hoy UTC
/// si falta); <see cref="SocioNegocioId"/> = un solo cliente (uno inexistente no es entidad de ruta: página vacía);
/// <see cref="Texto"/> busca por contenido en el código y el nombre comercial; <see cref="SoloConSaldo"/> = solo los clientes con
/// algún documento con restante ≠ 0 a la fecha de corte. Sin filtros: todos los clientes con algún movimiento registrado hasta
/// la fecha de corte.
/// </summary>
public sealed record EstadoCuentaCriterios(
    DateOnly? FechaCorte = null,
    Guid? SocioNegocioId = null,
    string? Texto = null,
    bool SoloConSaldo = false);
