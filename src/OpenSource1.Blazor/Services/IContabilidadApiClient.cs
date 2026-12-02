/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Application.Services.Contabilidad;

namespace OpenSource1.Blazor.Services;

/// <summary>Operaciones de la página de Contabilidad (Task 5.6) contra <c>api/contabilidad</c>.</summary>
public interface IContabilidadApiClient
{
    /// <summary><c>POST api/contabilidad/postear-costo-inventario</c> (CanModify): ejecuta el batch de costo de inventario.</summary>
    Task<PosteoCostoOperationResult> PostearCostoInventarioAsync(CancellationToken cancellationToken = default);
}

/// <summary>Resultado de ejecutar el batch: el resumen de la API si tuvo éxito; si no, el mensaje real de la API.</summary>
public sealed record PosteoCostoOperationResult(
    bool Succeeded, string Message, ResultadoPosteoCostoInventario? Valor = null, IReadOnlyList<string>? Errors = null);
