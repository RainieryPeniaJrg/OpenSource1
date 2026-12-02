/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.Notificaciones;

/// <summary>Pagination and unread filter; the authenticated reader is never input.</summary>
public sealed record NotificacionesFiltro(int Pagina = 1, int TamanoPagina = 20, bool SoloNoLeidas = false);
/// <summary>Minimal received sale notice, with this reader's first persisted receipt.</summary>
public sealed record NotificacionItem(Guid EventId, Guid VentaId, string FacturaId, decimal Total, string Moneda,
    DateTimeOffset FechaEvento, DateTimeOffset RecibidaAtUtc, bool Leida, DateTimeOffset? LeidaAtUtc);
/// <summary>A single coherent response snapshot, not a snapshot across HTTP requests.</summary>
public sealed record NotificacionesPagina(IReadOnlyList<NotificacionItem> Items, int Pagina, int TamanoPagina, long Total, long TotalPaginas);
/// <summary>Unread notices across the reader's entire audience.</summary>
public sealed record NotificacionesResumen(long NoLeidas);
public enum LecturaResultado { NoExiste, Registrada }
public interface INotificacionesLecturas
{
    Task<NotificacionesPagina> ConsultarAsync(string userId, NotificacionesFiltro filtro, CancellationToken ct);
    Task<NotificacionesResumen> ResumenAsync(string userId, CancellationToken ct);
    Task<LecturaResultado> MarcarAsync(string userId, Guid eventId, CancellationToken ct);
    Task MarcarTodasAsync(string userId, CancellationToken ct);
}