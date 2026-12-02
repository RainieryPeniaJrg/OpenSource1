/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using MediatR;
using Microsoft.Extensions.Logging;

namespace OpenSource1.Application.Common.Behaviors;

/// <summary>
/// Envuelve toda la cadena de behaviors: registra el inicio, el fin (éxito o excepción) y el
/// tiempo transcurrido de cada request de MediatR. Va primero en el pipeline para que el tiempo
/// medido incluya validación y transacción.
/// </summary>
public sealed class LoggingBehavior<TRequest, TResponse>(ILogger<LoggingBehavior<TRequest, TResponse>> logger)
    : IPipelineBehavior<TRequest, TResponse>
    where TRequest : notnull
{
    public async Task<TResponse> Handle(
        TRequest request, RequestHandlerDelegate<TResponse> next, CancellationToken cancellationToken)
    {
        var nombreRequest = typeof(TRequest).Name;
        var cronometro = System.Diagnostics.Stopwatch.StartNew();

        logger.LogInformation("Procesando {Request}", nombreRequest);

        try
        {
            var respuesta = await next(cancellationToken);
            logger.LogInformation(
                "Procesado {Request} en {ElapsedMilliseconds}ms", nombreRequest, cronometro.ElapsedMilliseconds);
            return respuesta;
        }
        catch (Exception ex)
        {
            logger.LogError(
                ex, "Error procesando {Request} tras {ElapsedMilliseconds}ms", nombreRequest, cronometro.ElapsedMilliseconds);
            throw;
        }
    }
}
