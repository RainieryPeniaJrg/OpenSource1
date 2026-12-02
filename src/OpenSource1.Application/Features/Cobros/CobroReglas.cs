/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.Cobros;

/// <summary>Reglas de entrada comunes al pago y a la aplicación (Task 6.5).</summary>
internal static class CobroReglas
{
    /// <summary>Cota de <c>numeric(18,4)</c>: 14 dígitos enteros.</summary>
    private const decimal ImporteMaximo = 99_999_999_999_999.99m;

    /// <summary>&gt; 0, 2 decimales como máximo (importe de un documento legal) y dentro de la cota de la columna.</summary>
    public static bool ImporteValido(decimal importe) =>
        importe > 0m && importe <= ImporteMaximo && decimal.Round(importe, 2) == importe;

    public static Error ImporteInvalido(string que) => new(
        "cobro.importe_invalido", $"{que} debe ser mayor que cero, menor que 1e14 y tener como máximo 2 decimales.", "Importe");
}
