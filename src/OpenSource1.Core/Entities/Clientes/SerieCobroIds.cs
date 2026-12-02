/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Entities.Clientes;

/// <summary>
/// Serie <c>COBRO</c> de los pagos de clientes (Task 6.5), sin huecos, sembrada con <c>HasData</c> e Ids fijos igual que
/// <see cref="Ventas.SerieFacturaVentaIds"/> y <see cref="Contabilidad.SerieContabilidadIds"/>. Su número es el
/// <c>NumeroDocumento</c> del movimiento de cliente Pago y la <c>ClaveOrigen</c> del movimiento y de su asiento.
/// </summary>
public static class SerieCobroIds
{
    public const string Codigo = "COBRO";

    public static readonly Guid SerieId = Guid.Parse("e1000000-0000-0000-0000-000000000009");
    public static readonly Guid LineaSerieId = Guid.Parse("e1000000-0000-0000-0000-00000000000a");
}
