/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>
/// Tipo de una fila de <c>MovimientosClienteDetalle</c> (spec 6.4, equivalente a <c>Detailed Cust. Ledg. Entry</c>). Se guarda
/// como <c>smallint</c>. Solo <see cref="Aplicacion"/> apunta a la contraparte (<c>MovimientoClienteAplicadoId</c>).
/// </summary>
public enum TipoDetalleCliente : short
{
    ImporteInicial = 1,
    Pago = 2,
    Aplicacion = 3,
    Descuento = 4,
    Redondeo = 5
}
