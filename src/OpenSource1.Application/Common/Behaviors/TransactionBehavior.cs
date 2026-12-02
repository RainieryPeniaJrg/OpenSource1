/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using OpenSource1.Application.Common.Messaging;
using OpenSource1.Application.Data.UnitOfWork;
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Common.Behaviors;

/// <summary>
/// Envuelve cada <see cref="ICommand{TResponse}"/> en una transacción de base de datos.
/// Cualquier otro <c>IRequest</c> (en particular un <see cref="IQuery{TResponse}"/>, o los
/// comandos existentes que todavía no implementan <see cref="ICommand{TResponse}"/>) pasa de
/// largo sin abrir transacción. Si ya hay una transacción activa (comando invocado dentro de
/// otro comando), tampoco abre una nueva: se une a la existente y deja que el ámbito raíz decida
/// el commit o el rollback.
/// </summary>
public sealed class TransactionBehavior<TRequest, TResponse>(IUnitOfWork unitOfWork)
    : IPipelineBehavior<TRequest, TResponse>
    where TRequest : notnull
{
    public async Task<TResponse> Handle(
        TRequest request, RequestHandlerDelegate<TResponse> next, CancellationToken cancellationToken)
    {
        if (request is not ICommand<TResponse> || unitOfWork.HayTransaccionActiva)
        {
            return await next(cancellationToken);
        }

        await using var ambito = await unitOfWork.BeginTransactionAsync(cancellationToken);
        var respuesta = await next(cancellationToken);

        // Un Result fallido deshace: no se commitea un comando que reportó error después de
        // haber escrito algo (p. ej. "no encontrado" tras un update parcial).
        if (respuesta is Result resultado && resultado.EsFallo)
        {
            await unitOfWork.RollbackAsync(cancellationToken);
            return respuesta;
        }

        await unitOfWork.CommitAsync(cancellationToken);
        return respuesta;
    }
}
