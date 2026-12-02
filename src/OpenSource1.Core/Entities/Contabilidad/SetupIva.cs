/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Core.Entities.Contabilidad;

/// <summary>
/// Intersección grupo de IVA de negocio × grupo de IVA de producto (spec 5.3, <c>SetupsIva</c>): tasa, cuentas de impuesto e
/// <see cref="IdentificadorIva"/> (clave de agrupación del cálculo de IVA, spec 6.3). <see cref="GrupoIvaProductoId"/> es el eje
/// principal (obligatorio); <see cref="GrupoIvaNegocioId"/> <see langword="null"/> es el comodín.
/// </summary>
public sealed class SetupIva : BaseEntity
{
    public Guid? GrupoIvaNegocioId { get; set; }

    public Guid GrupoIvaProductoId { get; set; }

    /// <summary>0-100 con hasta 5 decimales (<c>numeric(9,5)</c>); 0 si <see cref="TipoCalculoIva"/> es Exento.</summary>
    public decimal PorcentajeIva { get; set; }

    public Guid CuentaIvaVentasId { get; set; }

    public Guid? CuentaIvaComprasId { get; set; }

    public string IdentificadorIva { get; set; } = string.Empty;

    public TipoCalculoIva TipoCalculoIva { get; set; } = TipoCalculoIva.Normal;
}
