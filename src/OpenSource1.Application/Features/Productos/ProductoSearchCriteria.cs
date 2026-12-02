/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.Productos;

/// <summary>
/// <c>Existencia</c> reemplaza al antiguo <c>Stock</c> (Task 3.6), pero NO con la misma semántica de filtro exacto ("=")
/// que el resto de los campos numéricos: filtra "mayor o igual que" (<c>&gt;=</c>), porque sobre una cantidad derivada y
/// con hasta 6 decimales una igualdad exacta es poco útil. <c>StockState</c> es independiente y vale <c>"all"</c>
/// (o vacío), <c>"with"</c> (existencia &gt; 0) o <c>"without"</c> (existencia &lt;= 0); cualquier otro valor se trata
/// como <c>"all"</c>.
/// </summary>
public sealed record ProductoSearchCriteria(
    string? Codigo,
    string? Nombre,
    string? CategoriaCodigo,
    string? CategoriaNombre,
    string? UnidadMedidaCodigo,
    string? UnidadMedidaNombre,
    string? PrecioVenta,
    string? Existencia,
    string? StockState = null);
