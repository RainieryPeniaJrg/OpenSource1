/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.FechasRegistro.Dtos;

namespace OpenSource1.Blazor.Services;

/// <summary>
/// Cliente de <c>api/configuracion/fechas-registro</c> (Task 8.5): rango general y excepciones por usuario de las fechas de
/// registro permitidas. Solo el Administrador (<c>CanAdministrar</c>); cualquier otro rol recibe 403.
/// </summary>
public interface IFechasRegistroApiClient
{
    Task<FechasRegistroGeneralResponse?> GetGeneralAsync(CancellationToken cancellationToken = default);
    Task<GrupoOperationResult> UpdateGeneralAsync(FechasRegistroRangoInput input, CancellationToken cancellationToken = default);

    Task<IReadOnlyList<FechasRegistroUsuarioResponse>> ListUsuariosAsync(CancellationToken cancellationToken = default);
    Task<FechasRegistroUsuarioResponse?> GetUsuarioAsync(Guid id, CancellationToken cancellationToken = default);
    Task<GrupoOperationResult> CreateUsuarioAsync(Guid usuarioId, FechasRegistroRangoInput input, CancellationToken cancellationToken = default);
    Task<GrupoOperationResult> UpdateUsuarioAsync(Guid id, FechasRegistroRangoInput input, CancellationToken cancellationToken = default);
    Task<GrupoOperationResult> DeleteUsuarioAsync(Guid id, CancellationToken cancellationToken = default);
}

public sealed record FechasRegistroRangoInput(DateOnly? PermitirRegistroDesde, DateOnly? PermitirRegistroHasta);
