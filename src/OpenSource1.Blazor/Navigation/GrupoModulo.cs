/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Blazor.Navigation;

/// <summary>Grupo del menú, del inicio y de <c>/modulos/{Clave}</c>. <c>Icono</c> es el trazo <c>d</c> de un SVG 24×24.</summary>
public sealed record GrupoModulo(string Clave, string Titulo, string Icono, string Descripcion, int Orden);

/// <summary>
/// Módulo navegable. Visible si el usuario cumple <c>Politica</c> (si la hay) Y tiene alguno de <c>Roles</c> (si los hay).
/// <c>Ruta</c> es la ruta absoluta del listado sin query; <c>PalabrasClave</c> alimenta la búsqueda de módulos.
/// </summary>
public sealed record Modulo(
    string Clave,
    string Grupo,
    string Titulo,
    string Descripcion,
    string Ruta,
    string Icono,
    string? Politica,
    IReadOnlyList<string>? Roles,
    IReadOnlyList<string> PalabrasClave);
