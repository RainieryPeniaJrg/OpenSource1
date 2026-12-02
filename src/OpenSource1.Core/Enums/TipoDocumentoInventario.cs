/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>
/// Documento de negocio que originó el movimiento de inventario. Se guarda como <c>smallint</c>; valores nuevos se añaden al
/// final, nunca se renumeran.
/// </summary>
public enum TipoDocumentoInventario : short
{
    Ninguno = 0,
    RegistroDiario = 1,
    FacturaVenta = 2,

    /// <summary>Devolución de una nota de crédito de venta (Task 8.6): entrada <c>Venta</c> al costo de la salida original.</summary>
    NotaCreditoVenta = 3
}
