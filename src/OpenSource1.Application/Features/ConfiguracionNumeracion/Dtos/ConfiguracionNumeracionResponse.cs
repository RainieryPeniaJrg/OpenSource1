/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.ConfiguracionNumeracion.Dtos;

/// <summary>Serie predeterminada de un tipo de documento (una fila por <see cref="TipoDocumentoSerie"/>), con su <c>xmin</c>.</summary>
public sealed class ConfiguracionNumeracionResponse
{
    public TipoDocumentoSerie TipoDocumento { get; init; }
    public string TipoNombre => TipoDocumentoSerieNombres.Nombre(TipoDocumento);
    public Guid SerieId { get; init; }
    public string SerieCodigo { get; init; } = string.Empty;
    public string SerieDescripcion { get; init; } = string.Empty;
    public bool SerieActiva { get; init; }
    public long Xmin { get; init; }
}
