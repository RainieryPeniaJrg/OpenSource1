/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.Series.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Series;

/// <summary>Protecciones de una serie: ya emitió números, está en la configuración, o la usan plantillas/lotes de diario.</summary>
public sealed record UsoSerie(bool Usada, bool Asignada, bool Referenciada);

/// <summary>Tipo y actividad de una serie leídos con su fila bloqueada <c>FOR SHARE</c>.</summary>
public sealed record EstadoSerie(TipoDocumentoSerie Tipo, bool Activa);

/// <summary>Línea viva de una serie de un tipo, para detectar rangos solapados entre series del mismo tipo.</summary>
public sealed record LineaDeTipo(Guid LineaId, Guid SerieId, string SerieCodigo, string NumeroInicial, string NumeroFinal);

public interface ISerieReadRepository
{
    Task<SerieDetalleResponse?> GetByIdAsync(Guid id, DateOnly hoy, CancellationToken cancellationToken = default);

    Task<Result<PagedResult<SerieResponse>>> ListAsync(
        SerieSearchCriteria search, PageRequest paginacion, DateOnly hoy, CancellationToken cancellationToken = default);

    Task<UsoSerie> UsoAsync(Guid serieId, CancellationToken cancellationToken = default);

    Task<IReadOnlyList<LineaDeTipo>> LineasDelTipoAsync(TipoDocumentoSerie tipo, CancellationToken cancellationToken = default);

    /// <summary>
    /// Bloquea la fila de la serie <c>FOR UPDATE</c> (exige transacción) y devuelve su tipo, o null si no existe. Toda transacción de
    /// administración lo llama ANTES de leer o escribir sus líneas: mismo orden que el motor (Series antes que LineasSerie, sin
    /// interbloqueos) y un posteo en curso termina antes de que se evalúe si la serie o la línea están usadas.
    /// </summary>
    Task<TipoDocumentoSerie?> BloquearSerieAsync(Guid serieId, CancellationToken cancellationToken = default);

    /// <summary>
    /// Lee la serie <c>FOR SHARE</c> (exige transacción) y devuelve su tipo y si está activa, o null si no existe. Quien la usa como
    /// referencia (lotes de diario) la valida con esta lectura: un cambio de tipo o una desactivación concurrentes (que bloquean la
    /// fila <c>FOR UPDATE</c>) esperan a su commit o le hacen esperar y ver el valor ya confirmado. Mismo bloqueo que el motor.
    /// </summary>
    Task<EstadoSerie?> LeerSerieCompartidaAsync(Guid serieId, CancellationToken cancellationToken = default);

    /// <summary>
    /// Serializa (bloqueo consultivo de transacción, tras <see cref="BloquearSerieAsync"/>) las altas y cambios de líneas y de tipo
    /// de un mismo tipo de documento: dos administradores no pueden crear a la vez rangos solapados en series distintas.
    /// </summary>
    Task BloquearTipoAsync(TipoDocumentoSerie tipo, CancellationToken cancellationToken = default);

    /// <summary>
    /// Serializa (bloqueo consultivo de transacción) las altas y cambios de código con el mismo código normalizado: el segundo ve la
    /// serie confirmada por el primero y responde <c>serie.codigo_duplicado.conflicto</c> en vez de chocar con el índice único.
    /// Orden global: fila de la serie, código, tipo.
    /// </summary>
    Task BloquearCodigoAsync(string codigo, CancellationToken cancellationToken = default);
}
