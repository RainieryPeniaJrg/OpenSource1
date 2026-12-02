/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Features.FechasRegistro.Dtos;
using OpenSource1.Application.Features.FechasRegistro.Queries;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.FechasRegistro.Handlers;

public sealed class GetFechasRegistroGeneralQueryHandler(IFechasRegistroReadRepository readRepository)
    : IRequestHandler<GetFechasRegistroGeneralQuery, Result<FechasRegistroGeneralResponse>>
{
    public async Task<Result<FechasRegistroGeneralResponse>> Handle(GetFechasRegistroGeneralQuery request, CancellationToken cancellationToken) =>
        Result<FechasRegistroGeneralResponse>.Exito(
            await readRepository.GetGeneralAsync(cancellationToken)
            ?? throw new InvalidOperationException("Falta la fila sembrada de la configuración general de fechas de registro."));
}

public sealed class ListFechasRegistroUsuariosQueryHandler(IFechasRegistroReadRepository readRepository)
    : IRequestHandler<ListFechasRegistroUsuariosQuery, Result<IReadOnlyList<FechasRegistroUsuarioResponse>>>
{
    public async Task<Result<IReadOnlyList<FechasRegistroUsuarioResponse>>> Handle(
        ListFechasRegistroUsuariosQuery request, CancellationToken cancellationToken) =>
        Result<IReadOnlyList<FechasRegistroUsuarioResponse>>.Exito(await readRepository.ListUsuariosAsync(cancellationToken));
}

public sealed class GetFechasRegistroUsuarioByIdQueryHandler(IFechasRegistroReadRepository readRepository)
    : IRequestHandler<GetFechasRegistroUsuarioByIdQuery, Result<FechasRegistroUsuarioResponse>>
{
    public async Task<Result<FechasRegistroUsuarioResponse>> Handle(
        GetFechasRegistroUsuarioByIdQuery request, CancellationToken cancellationToken) =>
        await readRepository.GetUsuarioByIdAsync(request.Id, cancellationToken) is { } item
            ? Result<FechasRegistroUsuarioResponse>.Exito(item)
            : Result<FechasRegistroUsuarioResponse>.Fallo(FechasRegistroErrores.UsuarioNoEncontrado());
}
