/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Security;
using OpenSource1.Blazor.Navigation;

namespace OpenSource1.Blazor.Components;

/// <summary>
/// Acciones contextuales de un producto (Fix-Features C2), compartidas por la barra de la lista, las tarjetas y la ficha.
/// Todas reciben el id del producto seleccionado. <see cref="Ver"/> empieza por "Ficha"; la propia ficha usa
/// <see cref="VerDesdeFicha"/> (sin enlazarse a sí misma).
/// </summary>
public static class AccionesProducto
{
    public static IReadOnlyList<AccionPagina> Crear { get; } =
    [
        new("Ajuste en diario de inventario", IconosModulo.Lista, id => $"/diarios-inventario/nuevo?productoId={id}", ApplicationPolicies.CanAdd, RequiereSeleccion: true, LlevaRetorno: true),
    ];

    public static IReadOnlyList<AccionPagina> Ver { get; } =
    [
        new("Ficha", IconosModulo.Cubo, id => $"/productos/{id}", null, RequiereSeleccion: true),
        new("Existencias", IconosModulo.Tabla, id => $"/inventario/existencias?productoId={id}", ApplicationPolicies.CanConsult, RequiereSeleccion: true),
        new("Movimientos de producto", IconosModulo.Lista, id => $"/inventario/movimientos-producto?productoId={id}", ApplicationPolicies.CanConsult, RequiereSeleccion: true),
        new("Movimientos de valor", IconosModulo.Lista, id => $"/inventario/movimientos-valor?productoId={id}", ApplicationPolicies.CanConsult, RequiereSeleccion: true),
    ];

    /// <summary><see cref="Ver"/> sin "Ficha": para la propia ficha y para el menú ⋯ de las tarjetas (que ya muestran "Ficha").</summary>
    public static IReadOnlyList<AccionPagina> VerDesdeFicha { get; } = [.. Ver.Skip(1)];
}
