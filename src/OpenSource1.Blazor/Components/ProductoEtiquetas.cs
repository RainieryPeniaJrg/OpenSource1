/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;
using OpenSource1.Core.Enums;

namespace OpenSource1.Blazor.Components;

/// <summary>Rótulos en español de los enums del producto, compartidos por la UI y las exportaciones.</summary>
public static class ProductoEtiquetas
{
    /// <summary>
    /// Cultura de la app para cifras (Task 3.6: formato de <c>Existencia</c>). Compartida con el resto de la UI
    /// (paneles de productos y clientes usan la misma para moneda).
    /// </summary>
    public static readonly CultureInfo Cultura = CultureInfo.GetCultureInfo("es-DO");

    /// <summary>
    /// Formatea la existencia con los decimales de la unidad base del producto (0-6, ver <c>UnidadMedida.Decimales</c>),
    /// con separador de miles y sin notación científica (formato numérico fijo "N", nunca "E"/"G").
    /// </summary>
    public static string Existencia(decimal existencia, short unidadMedidaBaseDecimales)
    {
        var decimales = Math.Clamp(unidadMedidaBaseDecimales, (short)0, (short)6);
        return existencia.ToString($"N{decimales}", Cultura);
    }

    public static readonly IReadOnlyList<MetodoCosteo> Metodos = [MetodoCosteo.Promedio];

    public static readonly IReadOnlyList<BloqueoProducto> Bloqueos =
        [BloqueoProducto.Ninguno, BloqueoProducto.Venta, BloqueoProducto.Todo];

    public static string Metodo(MetodoCosteo valor) => valor switch
    {
        MetodoCosteo.Promedio => "Costo promedio",
        _ => $"Desconocido ({(short)valor})"
    };

    public static string Bloqueo(BloqueoProducto valor) => valor switch
    {
        BloqueoProducto.Ninguno => "Sin bloqueo",
        BloqueoProducto.Venta => "Bloqueado para la venta",
        BloqueoProducto.Todo => "Bloqueado totalmente",
        _ => $"Desconocido ({(short)valor})"
    };
}
