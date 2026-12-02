/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Core.Entities;

/// <summary>
/// Serie de numeración (spec no-series). Agrupa una o más <see cref="LineaSerie"/> vigentes por fecha. <see cref="TipoDocumento"/>
/// decide qué documento numera (el generador lo valida); una serie inactiva no numera ni se asigna. <see cref="PermiteHuecos"/> es
/// documental: el generador bloquea la línea igual en ambos casos (D9).
/// </summary>
public sealed class Serie : BaseEntity
{
    public required string Codigo { get; set; }
    public required string Descripcion { get; set; }
    public TipoDocumentoSerie TipoDocumento { get; set; }
    public bool PermiteHuecos { get; set; }
    public bool Activa { get; set; } = true;
}
