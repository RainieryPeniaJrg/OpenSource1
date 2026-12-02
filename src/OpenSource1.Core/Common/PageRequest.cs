/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Common;

public sealed record PageRequest(
    int Pagina = 1,
    int TamanoPagina = PageRequest.TamanoPorDefecto,
    string? OrdenarPor = null,
    bool Descendente = true)
{
    public const int TamanoPorDefecto = 50;
    public const int TamanoMaximo = 200;

    public PageRequest Normalizar() => this with
    {
        Pagina = Pagina < 1 ? 1 : Pagina,
        TamanoPagina = TamanoPagina switch
        {
            < 1 => TamanoPorDefecto,
            > TamanoMaximo => TamanoMaximo,
            _ => TamanoPagina,
        },
    };

    /// <summary>
    /// Filas a saltar, <c>(Pagina - 1) * TamanoPagina</c> calculado en 64 bits y ACOTADO a [0, <see cref="int.MaxValue"/>]
    /// (Task 7.5): una página enorme desbordaba el <c>int</c> y daba un OFFSET negativo (500 en Postgres). Acotado, esa página
    /// queda más allá de cualquier dato real y el listado responde 200 con una página vacía que conserva la página pedida.
    /// Todos los listados, incluidas las vistas de la Fase 7, siguen este contrato (las páginas Blazor saltan a la última).
    /// </summary>
    public int Offset => (int)Math.Clamp((long)(Pagina - 1) * TamanoPagina, 0L, int.MaxValue);
}
