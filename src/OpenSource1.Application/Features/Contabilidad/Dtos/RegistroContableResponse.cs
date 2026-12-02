/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Enums;

namespace OpenSource1.Application.Features.Contabilidad.Dtos;

/// <summary>DTO de lectura de un registro contable (append-only). <see cref="Movimientos"/> y los totales se derivan del libro.</summary>
public sealed class RegistroContableResponse
{
    public long Id { get; init; }
    public string NumeroRegistro { get; init; } = string.Empty;
    public long DesdeMovimiento { get; init; }
    public long HastaMovimiento { get; init; }
    public int Movimientos { get; init; }
    public decimal TotalDebito { get; init; }
    public decimal TotalCredito { get; init; }
    public TipoOrigenMovimiento TipoOrigen { get; init; }
    public string ClaveOrigen { get; init; } = string.Empty;
    public DateTime FechaCreacion { get; init; }
    public string CreadoPor { get; init; } = string.Empty;
}
