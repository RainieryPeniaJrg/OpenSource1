/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>Tipo de línea de una factura de venta (Fase 6). Se guarda como <c>smallint</c>.</summary>
public enum TipoLineaFactura : short
{
    /// <summary>Venta de un producto: mueve inventario al postear y acredita Ventas por (GrupoNegocio × GrupoProducto).</summary>
    Producto = 1,

    /// <summary>Importe contra una cuenta contable (Posteo, no bloqueada, <c>PosteoDirecto</c>); no mueve inventario.</summary>
    CuentaContable = 2,

    /// <summary>Solo texto: sin importes.</summary>
    Comentario = 3
}
