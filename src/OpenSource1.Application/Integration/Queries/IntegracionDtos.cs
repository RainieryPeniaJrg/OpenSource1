/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.ComponentModel.DataAnnotations;
namespace OpenSource1.Application.Integration.Queries;

public sealed class IntegracionFiltro
{
    public Guid? VentaId { get; set; }
    public Guid? EventId { get; set; }
    public string? Estado { get; set; }
    [Range(1, int.MaxValue)] public int Page { get; set; } = 1;
    [Range(1, 100)] public int PageSize { get; set; } = 20;
}
public sealed record IntegracionEvento(Guid EventId, Guid VentaId, string FacturaId, string Estado,
    int Attempts, DateTimeOffset OccurredAtUtc, DateTimeOffset? PublishedAtUtc,
    DateTimeOffset? ReceivedAtUtc, string? SafeError, int ReplayCount);
public sealed record IntegracionPagina(int Page, int PageSize, int Total, IReadOnlyList<IntegracionEvento> Items);
