/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Globalization;

namespace OpenSource1.Blazor.Components;

/// <summary>
/// Lectura de fechas de un <c>&lt;input type="date"&gt;</c>. Mismo motivo que <see cref="EntradaDecimal"/>: el
/// binder de formularios SSR de Blazor interpreta los tipos primitivos (incluido <see cref="DateOnly"/>) con la
/// cultura del servidor, y un <c>&lt;input type="date"&gt;</c> siempre envía <c>yyyy-MM-dd</c> (formato HTML,
/// independiente del idioma mostrado en el navegador) sin importar la cultura configurada en el servidor; por
/// eso la fecha viaja como texto y se interpreta aquí con <see cref="CultureInfo.InvariantCulture"/> y el formato
/// exacto, en vez de depender del binder.
/// </summary>
public static class EntradaFecha
{
    public const string MensajePorDefecto = "La fecha no es válida.";

    /// <summary>Vacío o solo espacios = no informada (false, sin error: la obligatoriedad la valida el llamador).</summary>
    public static bool TryParse(string? texto, out DateOnly valor, out string? error, string etiqueta = "La fecha")
    {
        valor = default;
        error = null;

        if (string.IsNullOrWhiteSpace(texto))
        {
            return false;
        }

        if (DateOnly.TryParseExact(texto.Trim(), "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out valor))
        {
            return true;
        }

        error = $"{etiqueta} no es válida.";
        return false;
    }

    /// <summary>Formato de edición esperado por <c>&lt;input type="date"&gt;</c>.</summary>
    public static string Formatear(DateOnly valor) => valor.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);

    public static string Formatear(DateOnly? valor) => valor is { } v ? Formatear(v) : string.Empty;
}
