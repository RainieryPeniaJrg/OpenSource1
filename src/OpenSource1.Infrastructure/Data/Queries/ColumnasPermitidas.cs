/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Collections.Frozen;

namespace OpenSource1.Infrastructure.Data.Queries;

/// <summary>
/// Lista blanca de columnas que pueden interpolarse en SQL. Cierra el sink de inyección
/// que existía al construir cláusulas con el nombre de columna sin validar.
/// </summary>
internal sealed class ColumnasPermitidas
{
    private readonly FrozenSet<string> _columnas;

    public ColumnasPermitidas(params string[] columnas) =>
        _columnas = columnas.ToFrozenSet(StringComparer.Ordinal);

    public bool EsValida(string? columna) =>
        !string.IsNullOrWhiteSpace(columna) && _columnas.Contains(columna);

    public string Citar(string columna)
    {
        if (!EsValida(columna))
        {
            throw new ArgumentException($"Columna no permitida: '{columna}'.", nameof(columna));
        }

        // Defensa en profundidad: aunque la allow-list solo se puebla con literales de código,
        // duplicar comillas internas es la forma correcta de escapar identificadores en
        // PostgreSQL si alguna vez una columna válida contuviera una.
        return $"\"{columna.Replace("\"", "\"\"")}\"";
    }
}
