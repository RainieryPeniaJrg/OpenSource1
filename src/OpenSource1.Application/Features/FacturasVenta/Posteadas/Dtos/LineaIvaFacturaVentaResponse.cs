/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.FacturasVenta.Posteadas.Dtos;

/// <summary>Línea de IVA (un grupo por identificador) de una factura posteada, con el número ACTUAL de la cuenta de IVA.</summary>
public sealed class LineaIvaFacturaVentaResponse
{
    public long Id { get; init; }
    public string IdentificadorIva { get; init; } = string.Empty;
    public decimal PorcentajeIva { get; init; }
    public decimal BaseImponible { get; init; }
    public decimal ImporteIva { get; init; }
    public Guid CuentaIvaId { get; init; }
    public string? CuentaIvaNumero { get; init; }
}
