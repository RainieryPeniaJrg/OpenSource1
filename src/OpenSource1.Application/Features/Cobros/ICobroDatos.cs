/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Cobros;

/// <summary>Socio vivo bloqueado <c>FOR SHARE</c> por un cobro, con lo que el cobro necesita de él.</summary>
public sealed record SocioCobro(Guid Id, BloqueoSocioNegocio Bloqueado, Guid? GrupoClienteContableId);

/// <summary>
/// Acceso a datos de los cobros (Task 6.5) con Dapper sobre la transacción de <c>IDbSession</c> (la misma que enrola EF y que usan
/// <c>IRegistroMovimientosCliente</c> e <c>IRegistroContable</c>). Requiere una transacción activa (lanza
/// <see cref="InvalidOperationException"/> si no la hay).
/// </summary>
public interface ICobroDatos
{
    /// <summary>
    /// Bloqueo compartido (<c>FOR SHARE</c>, orden de Id, sin repetir) de los socios VIVOS (no borrados) de <paramref name="ids"/>
    /// hasta el commit, y sus datos leídos con el bloqueo ya tomado. Mismo papel que en el posteo de facturas: el borrado del
    /// socio (<c>FOR UPDATE</c> + guarda de uso) espera al cobro y después ve su movimiento (409), o el cobro espera al borrado y
    /// no encuentra el socio (400). Los socios inexistentes o borrados no aparecen en el resultado.
    /// </summary>
    Task<IReadOnlyList<SocioCobro>> BloquearSociosAsync(IEnumerable<Guid> ids, CancellationToken cancellationToken = default);
}
