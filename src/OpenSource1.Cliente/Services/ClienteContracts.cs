/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Cliente.Services;
public sealed record ClienteApiResultado<T>(int Status,T? Data,string? Code);
public sealed record ClienteProducto(Guid Id,string Codigo,string Nombre,decimal PrecioVenta,decimal Existencia,string CategoriaNombre,string UnidadMedidaNombre,short UnidadMedidaBaseDecimales);
public sealed record ClienteCatalogo(IReadOnlyList<ClienteProducto> Items,int Pagina,int TamanoPagina,long Total,int TotalPaginas);
public sealed record ClienteFiltro(int Pagina=1,int TamanoPagina=20,string? Codigo=null,string? Nombre=null,string? CategoriaCodigo=null,string? CategoriaNombre=null,string? UnidadMedidaCodigo=null,string? UnidadMedidaNombre=null,string? PrecioVenta=null,string? Existencia=null,string StockState="all",string OrdenarPor="Codigo",bool Descendente=false);
