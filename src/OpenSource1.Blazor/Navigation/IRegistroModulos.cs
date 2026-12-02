/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Claims;

namespace OpenSource1.Blazor.Navigation;

public interface IRegistroModulos
{
    IReadOnlyList<GrupoModulo> Grupos { get; }

    IReadOnlyList<Modulo> Todos { get; }

    /// <summary>Módulos que el usuario puede abrir (política Y rol), en el orden del catálogo. Anónimo: ninguno.</summary>
    Task<IReadOnlyList<Modulo>> VisiblesAsync(ClaimsPrincipal usuario);

    /// <summary>Grupos con al menos un módulo visible, por <c>Orden</c>.</summary>
    Task<IReadOnlyList<GrupoModulo>> GruposVisiblesAsync(ClaimsPrincipal usuario);

    GrupoModulo? BuscarGrupo(string? clave);

    /// <summary>
    /// Módulo cuya ruta (o una de <see cref="CatalogoModulos.RutasAsociadas"/>) es el prefijo (por segmentos) más largo de
    /// <paramref name="ruta"/>; query ignorada.
    /// </summary>
    Modulo? ModuloDeRuta(string? ruta);
}
