/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.FechasRegistro.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.FechasRegistro.Commands;

/// <summary>Modifica el rango general (fila única sembrada). Límites null = sin límite.</summary>
public sealed record UpdateFechasRegistroGeneralCommand(DateOnly? PermitirRegistroDesde, DateOnly? PermitirRegistroHasta)
    : IRequest<Result<FechasRegistroGeneralResponse>>;

/// <summary>Alta de la excepción de un usuario (uno por usuario). El usuario debe existir en Identity.</summary>
public sealed record CreateFechasRegistroUsuarioCommand(Guid UsuarioId, DateOnly? PermitirRegistroDesde, DateOnly? PermitirRegistroHasta)
    : IRequest<Result<FechasRegistroUsuarioResponse>>;

/// <summary>Modifica el rango de una excepción de usuario (el usuario no cambia: para otro usuario, otra fila).</summary>
public sealed record UpdateFechasRegistroUsuarioCommand(Guid Id, DateOnly? PermitirRegistroDesde, DateOnly? PermitirRegistroHasta)
    : IRequest<Result<FechasRegistroUsuarioResponse>>;

/// <summary>Borra la excepción: el usuario vuelve al rango general.</summary>
public sealed record DeleteFechasRegistroUsuarioCommand(Guid Id) : IRequest<Result>;
