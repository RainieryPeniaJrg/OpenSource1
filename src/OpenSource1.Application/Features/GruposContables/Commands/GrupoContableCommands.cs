/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.GruposContables.Dtos;
using OpenSource1.Core.Common;
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.GruposContables.Commands;

public sealed record CreateGrupoContableCommand(TipoGrupoContable Tipo, string Codigo, string Descripcion)
    : IRequest<Result<GrupoContableResponse>>;

/// <summary>
/// Modificación de un grupo contable simple. <c>Codigo</c> y <c>Descripcion</c> son de reemplazo completo (los únicos
/// campos). <c>Xmin</c> es obligatorio (concurrencia optimista vía <c>xmin</c>): si no coincide con el vigente, 409
/// <c>entidad.modificada_por_otro</c>.
/// </summary>
public sealed record UpdateGrupoContableCommand(TipoGrupoContable Tipo, Guid Id, string Codigo, string Descripcion, long Xmin)
    : IRequest<Result<GrupoContableResponse>>;

public sealed record DeleteGrupoContableCommand(TipoGrupoContable Tipo, Guid Id) : IRequest<Result>;
