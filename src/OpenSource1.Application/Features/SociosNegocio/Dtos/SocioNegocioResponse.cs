/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.SociosNegocio.Dtos;

/// <summary>
/// DTO de lectura del socio de negocio. Usa propiedades <c>init</c> (no un record posicional)
/// para que Dapper pueda poblarlo. Los enums se serializan como número (su valor de
/// <c>smallint</c>).
/// </summary>
public sealed class SocioNegocioResponse
{
    public Guid Id { get; init; }
    public string Codigo { get; init; } = string.Empty;
    public TipoSocioNegocio Tipo { get; init; }
    public string NombreComercial { get; init; } = string.Empty;
    public string? RazonSocial { get; init; }
    public TipoDocumentoFiscal TipoDocumentoFiscal { get; init; }
    public string? NumeroDocumentoFiscal { get; init; }
    public string? Email { get; init; }
    public string? Telefono { get; init; }
    public string? DireccionLinea1 { get; init; }
    public string? DireccionLinea2 { get; init; }
    public string? Ciudad { get; init; }
    public string? Sector { get; init; }
    public string? PaisCodigo { get; init; }
    public string? PaisNombre { get; init; }
    public Guid? TerminoPagoId { get; init; }
    public decimal LimiteCredito { get; init; }
    public BloqueoSocioNegocio Bloqueado { get; init; }
    public string? ImagePath { get; init; }

    // Clasificación contable (Task 5.3): Id y Código de cada grupo (Código null si no tiene grupo o el grupo ya no existe).
    public Guid? GrupoNegocioId { get; init; }
    public string? GrupoNegocioCodigo { get; init; }
    public Guid? GrupoIvaNegocioId { get; init; }
    public string? GrupoIvaNegocioCodigo { get; init; }
    public Guid? GrupoClienteContableId { get; init; }
    public string? GrupoClienteContableCodigo { get; init; }
    public DateTime CreatedAtUtc { get; init; }
    public DateTime? UpdatedAtUtc { get; init; }
    public string CreatedBy { get; init; } = string.Empty;
    public string? UpdatedBy { get; init; }
}
