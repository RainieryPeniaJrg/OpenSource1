/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.FechasRegistro.Dtos;

/// <summary>Configuración general de las fechas de registro permitidas (fila única). Límites null = sin límite.</summary>
public sealed class FechasRegistroGeneralResponse
{
    public DateOnly? PermitirRegistroDesde { get; init; }
    public DateOnly? PermitirRegistroHasta { get; init; }
    public DateTime? UpdatedAtUtc { get; init; }
    public string? UpdatedBy { get; init; }
}

/// <summary>Excepción por usuario a las fechas de registro permitidas.</summary>
public sealed class FechasRegistroUsuarioResponse
{
    public Guid Id { get; init; }
    public Guid UsuarioId { get; init; }
    public string NombreUsuario { get; init; } = string.Empty;
    public DateOnly? PermitirRegistroDesde { get; init; }
    public DateOnly? PermitirRegistroHasta { get; init; }
    public DateTime CreatedAtUtc { get; init; }
    public DateTime? UpdatedAtUtc { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public string? UpdatedBy { get; init; }
}
