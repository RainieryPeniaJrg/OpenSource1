/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.Busqueda.Dtos;

/// <summary>Un resultado de la búsqueda global: <c>Ruta</c> es la ruta de la UI (Blazor) que abre el registro.</summary>
public sealed record ResultadoBusqueda(string Tipo, string Id, string Titulo, string? Subtitulo, string Ruta);

public sealed record GrupoResultadosBusqueda(string Tipo, string Titulo, IReadOnlyList<ResultadoBusqueda> Items);

/// <summary>Siempre los 6 grupos de <see cref="TiposResultadoBusqueda"/>, en ese orden, aunque estén vacíos.</summary>
public sealed record BusquedaGlobalResponse(IReadOnlyList<GrupoResultadosBusqueda> Grupos);

public static class TiposResultadoBusqueda
{
    public const string Clientes = "clientes";
    public const string Productos = "productos";
    public const string Facturas = "facturas";
    public const string BorradoresFactura = "borradoresFactura";
    public const string NotasCredito = "notasCredito";
    public const string BorradoresNotaCredito = "borradoresNotaCredito";
}
