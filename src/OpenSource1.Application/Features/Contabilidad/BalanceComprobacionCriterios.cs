/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.Contabilidad;

/// <summary>
/// Rango de <c>GET api/contabilidad/balance-comprobacion</c> sobre <c>FechaRegistro</c>, ambos extremos incluidos. Sin
/// <see cref="Desde"/>, el rango empieza con el libro (saldo inicial 0); sin <see cref="Hasta"/>, no tiene límite superior.
/// </summary>
public sealed record BalanceComprobacionCriterios(DateOnly? Desde = null, DateOnly? Hasta = null);
