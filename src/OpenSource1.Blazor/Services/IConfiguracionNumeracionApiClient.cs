/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.ConfiguracionNumeracion.Dtos;
using OpenSource1.Core.Enums;

namespace OpenSource1.Blazor.Services;

/// <summary>
/// Cliente tipado de <c>api/configuracion/numeracion</c> (spec no-series): la serie predeterminada de cada tipo de documento.
/// Consultar = CanConsult; cambiar = CanAdministrar en la API (con <c>xmin</c>).
/// </summary>
public interface IConfiguracionNumeracionApiClient
{
    /// <summary>Una fila por tipo de documento. Un error de la API lanza <see cref="HttpRequestException"/>.</summary>
    Task<IReadOnlyList<ConfiguracionNumeracionResponse>> ListAsync(CancellationToken cancellationToken = default);

    Task<VentaOperationResult<ConfiguracionNumeracionResponse>> UpdateAsync(
        TipoDocumentoSerie tipo, Guid serieId, long xmin, CancellationToken cancellationToken = default);
}
