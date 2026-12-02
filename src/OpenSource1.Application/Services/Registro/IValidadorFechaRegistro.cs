/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Services.Registro;

/// <summary>
/// Validación de la fecha de registro de un posteo contra las fechas permitidas (Task 8.5): si el usuario actual
/// (<c>IUsuarioActual.Id</c>) tiene una excepción propia manda SOLO su rango; si no (o si es un proceso del sistema, sin Id),
/// el rango general. Un fallo es <c>registro.fecha_no_permitida</c> con el rango vigente y su origen en el mensaje y
/// <c>Campo = "FechaRegistro"</c> (el llamador lo adapta, p. ej. <c>Lineas[n].FechaRegistro</c>).
/// </summary>
/// <remarks>
/// Lo consumen los comandos de posteo (diarios, facturas, notas de crédito, cobros y aplicaciones) ANTES de escribir nada,
/// dentro de su transacción; no los procesos del sistema (batch de costo, ajuste de costo) ni el alta/edición de borradores.
/// El rango vigente se lee una sola vez por instancia (scoped: una petición/un posteo) aunque se validen varias fechas.
/// </remarks>
public interface IValidadorFechaRegistro
{
    Task<Result> ValidarAsync(DateOnly fecha, CancellationToken cancellationToken = default);
}
