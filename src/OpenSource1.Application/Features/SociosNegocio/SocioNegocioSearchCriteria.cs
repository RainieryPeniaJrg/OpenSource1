/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.SociosNegocio;

/// <summary>
/// Criterios del listado. <c>Codigo</c> y <c>NumeroDocumentoFiscal</c> usan la misma sintaxis de texto
/// que el resto (<c>*</c>, <c>||</c>, <c>&amp;&amp;</c>, sin distinguir mayúsculas); <c>Tipo</c> es una
/// igualdad exacta sobre el <c>smallint</c> del enum (un valor fuera del enum es un 400, no una
/// lista vacía).
/// </summary>
public sealed record SocioNegocioSearchCriteria(
    string? NombreComercial,
    string? Email,
    string? Telefono,
    string? DireccionLinea1,
    string? Sector,
    string? PaisNombre,
    string? Codigo = null,
    TipoSocioNegocio? Tipo = null,
    string? NumeroDocumentoFiscal = null);
