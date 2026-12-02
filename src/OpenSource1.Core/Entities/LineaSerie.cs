/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Core.Entities;

/// <summary>
/// Rango de una <see cref="Serie"/> vigente desde <see cref="FechaInicial"/>. Números con prefijo: <see cref="NumeroInicial"/>,
/// <see cref="NumeroFinal"/> y <see cref="NumeroAviso"/> comparten prefijo y ancho; <see cref="UltimoNumeroUsado"/> guarda el
/// último número emitido con su formato completo (vacío o menor que el inicial = línea sin usar).
/// </summary>
public sealed class LineaSerie : BaseEntity
{
    public Guid SerieId { get; set; }
    public required string NumeroInicial { get; set; }
    public required string NumeroFinal { get; set; }

    /// <summary>Opcional, mismo prefijo y ancho que el rango: al alcanzarlo, el número emitido lleva una advertencia.</summary>
    public string? NumeroAviso { get; set; }

    public required string UltimoNumeroUsado { get; set; }
    public DateOnly FechaInicial { get; set; }
    public int Incremento { get; set; } = 1;
    public bool Bloqueada { get; set; }
}
