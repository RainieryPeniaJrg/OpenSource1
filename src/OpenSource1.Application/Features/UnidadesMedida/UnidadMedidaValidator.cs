/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Features.UnidadesMedida;

/// <summary>
/// Validación compartida entre Create/Update: UnidadMedida es una entidad plana sin value
/// objects, así que las reglas viven aquí (mismo patrón que <c>TerminoPagoValidator</c>).
/// </summary>
internal static class UnidadMedidaValidator
{
    public const int DecimalesMaximos = 6;

    public static IReadOnlyList<Error> Validar(string codigo, string nombre, short decimales)
    {
        var errores = new List<Error>();

        if (string.IsNullOrWhiteSpace(codigo))
        {
            errores.Add(new Error("unidad_medida.codigo_requerido", "El código es obligatorio.", "Codigo"));
        }
        else if (codigo.Trim().Length > 10)
        {
            errores.Add(new Error("unidad_medida.codigo_invalido", "El código no puede superar los 10 caracteres.", "Codigo"));
        }

        if (string.IsNullOrWhiteSpace(nombre))
        {
            errores.Add(new Error("unidad_medida.nombre_requerido", "El nombre es obligatorio.", "Nombre"));
        }
        else if (nombre.Trim().Length > 50)
        {
            errores.Add(new Error("unidad_medida.nombre_invalido", "El nombre no puede superar los 50 caracteres.", "Nombre"));
        }

        if (decimales < 0 || decimales > DecimalesMaximos)
        {
            errores.Add(new Error(
                "unidad_medida.decimales_invalido", $"Los decimales deben estar entre 0 y {DecimalesMaximos}.", "Decimales"));
        }

        return errores;
    }

    /// <summary>El código de unidad se normaliza a mayúsculas, igual que hacía el catálogo estático.</summary>
    public static string NormalizarCodigo(string codigo) => codigo.Trim().ToUpperInvariant();
}
