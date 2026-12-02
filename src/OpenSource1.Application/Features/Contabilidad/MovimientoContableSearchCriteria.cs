/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.Contabilidad;

/// <summary>
/// Filtros de <c>GET api/contabilidad/movimientos</c>: cuenta y rango de <c>FechaRegistro</c> (ambos extremos incluidos) de la
/// Task 5.5; y, desde la Task 7.4, tipo de documento (<c>int</c> para validar con 400 los valores fuera del enum), número de
/// documento (por contenido, sin distinguir mayúsculas), socio de negocio y registro contable (el asiento completo). Los nuevos
/// van al final y son opcionales: el contrato anterior no cambia.
/// </summary>
public sealed record MovimientoContableSearchCriteria(
    Guid? CuentaContableId,
    DateOnly? Desde,
    DateOnly? Hasta,
    int? TipoDocumento = null,
    string? NumeroDocumento = null,
    Guid? SocioNegocioId = null,
    long? RegistroContableId = null);
