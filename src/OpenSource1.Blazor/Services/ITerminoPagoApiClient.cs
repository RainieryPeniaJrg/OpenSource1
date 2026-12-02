/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Features.TerminosPago.Dtos;
using OpenSource1.Core.Common;

namespace OpenSource1.Blazor.Services;

public interface ITerminoPagoApiClient
{
    Task<PagedResult<TerminoPagoResponse>> ListAsync(TerminoPagoSearchFilter? filter = null, PageRequest? paginacion = null, CancellationToken cancellationToken = default);
    /// <summary>Recorre todas las páginas del listado (tamaño de página máximo); alimenta el selector de término de pago.</summary>
    Task<IReadOnlyList<TerminoPagoResponse>> ListAllAsync(CancellationToken cancellationToken = default);

    Task<TerminoPagoResponse?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
    Task<TerminoPagoOperationResult> CreateAsync(TerminoPagoInput input, CancellationToken cancellationToken = default);
    Task<TerminoPagoOperationResult> UpdateAsync(Guid id, TerminoPagoInput input, CancellationToken cancellationToken = default);
    Task<TerminoPagoOperationResult> DeleteAsync(Guid id, CancellationToken cancellationToken = default);
}

public sealed record TerminoPagoSearchFilter(string? Codigo, string? Descripcion);

public sealed record TerminoPagoInput(
    string Codigo, string Descripcion, int DiasVencimiento, int DiasDescuento, decimal PorcentajeDescuento);

public sealed record TerminoPagoOperationResult(bool Succeeded, string Message, Guid? EntityId = null);
