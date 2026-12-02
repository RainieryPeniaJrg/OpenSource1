/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Abstractions;
using OpenSource1.Core.Common;

namespace OpenSource1.Core.ValueObjects;

public sealed class DireccionFiscal : ValueObject
{
    private DireccionFiscal(string linea1, string? linea2)
    {
        Linea1 = linea1;
        Linea2 = linea2;
    }

    public string Linea1 { get; }
    public string? Linea2 { get; }

    /// <param name="linea1">Línea 1 de la dirección.</param>
    /// <param name="linea2">Línea 2 de la dirección (opcional, sin validación).</param>
    /// <param name="nombreCampoLinea1">
    /// Nombre del campo de <paramref name="linea1"/> tal como lo conoce el llamante (p. ej.
    /// <c>nameof(request.DireccionLinea1)</c>). El value object no conoce la forma del DTO que lo
    /// invoca, así que si no se indica se usa <c>nameof(linea1)</c> como respaldo.
    /// </param>
    public static DireccionFiscal Of(string linea1, string? linea2, string? nombreCampoLinea1 = null)
    {
        var campo = nombreCampoLinea1 ?? nameof(linea1);

        if (string.IsNullOrWhiteSpace(linea1))
        {
            throw new ErroresDeDominioException(new Error(
                "direccion.linea1_requerida", "La línea 1 de la dirección es obligatoria.", campo));
        }

        var linea2Normalizada = string.IsNullOrWhiteSpace(linea2) ? null : linea2.Trim();

        return new DireccionFiscal(linea1.Trim(), linea2Normalizada);
    }

    protected override IEnumerable<object?> GetEqualityComponents()
    {
        yield return Linea1;
        yield return Linea2;
    }
}
