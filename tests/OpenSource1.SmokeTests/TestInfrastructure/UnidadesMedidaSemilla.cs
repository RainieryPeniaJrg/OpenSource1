/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.SmokeTests.TestInfrastructure;

/// <summary>Catálogo que la migración AddUnidadesMedida debe sembrar (Codigo, Nombre, Decimales).</summary>
internal static class UnidadesMedidaSemilla
{
    public static readonly IReadOnlyList<(string Codigo, string Nombre, short Decimales)> Catalogo =
    [
        ("UND", "Unidad", 0),
        ("KG", "Kilogramo", 3),
        ("GR", "Gramo", 0),
        ("LT", "Litro", 3),
        ("ML", "Mililitro", 0),
        ("CJA", "Caja", 0),
        ("DOC", "Docena", 0),
        ("PAQ", "Paquete", 0),
        ("MT", "Metro", 2),
        ("LB", "Libra", 3),
    ];
}
