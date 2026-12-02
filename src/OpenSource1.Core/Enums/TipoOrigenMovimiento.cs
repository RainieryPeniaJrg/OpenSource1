/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Enums;

/// <summary>
/// Subsistema que generó el movimiento (para trazabilidad e idempotencia vía <c>ClaveOrigen</c>).
/// Se guarda como <c>smallint</c>. <see cref="Migracion"/> = 99 la usa la migración de datos de la
/// Task 3.6 para el Stock legado. <see cref="CostoInventario"/> = 4 (Task 5.5) la usa el batch de contabilización del
/// costo de inventario (Task 5.6). <see cref="FacturaVenta"/> = 2 lo usa el posteo de facturas (Task 6.4) y
/// <see cref="Cobro"/> = 5, los cobros de clientes (Task 6.5). Valores nuevos se añaden, nunca se renumeran.
/// </summary>
public enum TipoOrigenMovimiento : short
{
    Diario = 1,
    FacturaVenta = 2,
    AjusteCosto = 3,
    CostoInventario = 4,
    Cobro = 5,

    /// <summary>Posteo de notas de crédito de venta (Task 8.6): documento, devolución de inventario, cliente y asiento.</summary>
    NotaCreditoVenta = 6,

    Migracion = 99
}
