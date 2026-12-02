/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Core.Entities;

/// <summary>
/// Serie predeterminada de un tipo de documento (spec no-series, "Enfoque 1"): una fila por <see cref="TipoDocumentoSerie"/>. Los
/// borradores guardan sus series al crearse: cambiar esta tabla no afecta a documentos ya creados.
/// </summary>
public sealed class ConfiguracionNumeracion : BaseEntity
{
    public TipoDocumentoSerie TipoDocumento { get; set; }
    public Guid SerieId { get; set; }
}

public static class ConfiguracionNumeracionIds
{
    public static Guid De(TipoDocumentoSerie tipo) => Guid.Parse($"e2000000-0000-0000-0000-{(short)tipo:D12}");
}
