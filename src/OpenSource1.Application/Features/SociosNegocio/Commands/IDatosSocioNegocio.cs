/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.SociosNegocio.Commands;

/// <summary>
/// Datos editables de un socio de negocio, comunes a Create y Update. Excluye a propósito
/// <c>Codigo</c>: lo asigna el sistema en el alta (serie <c>SOCIOS</c>) y no se puede modificar.
/// </summary>
public interface IDatosSocioNegocio
{
    string NombreComercial { get; }
    string? RazonSocial { get; }
    TipoSocioNegocio Tipo { get; }
    TipoDocumentoFiscal TipoDocumentoFiscal { get; }
    string? NumeroDocumentoFiscal { get; }
    string? Email { get; }
    string? Telefono { get; }
    string? DireccionLinea1 { get; }
    string? DireccionLinea2 { get; }
    string? Ciudad { get; }
    string? Sector { get; }
    string? PaisCodigo { get; }
    Guid? TerminoPagoId { get; }
    decimal LimiteCredito { get; }
    BloqueoSocioNegocio Bloqueado { get; }
    string? ImagePath { get; }

    /// <summary>Grupos contables (Task 5.3). En Update ya resueltos contra lo guardado (null = conservar).</summary>
    Guid? GrupoNegocioId { get; }
    Guid? GrupoIvaNegocioId { get; }
    Guid? GrupoClienteContableId { get; }
}
