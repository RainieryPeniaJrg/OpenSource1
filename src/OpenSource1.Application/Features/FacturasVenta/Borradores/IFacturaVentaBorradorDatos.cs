/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.Application.Features.FacturasVenta.Borradores;

/// <summary>Escrituras masivas del borrador por SQL directo (Dapper, en la transacción del llamador).</summary>
public interface IFacturaVentaBorradorDatos
{
    /// <summary>
    /// Borrado lógico de TODAS las líneas vivas del borrador (mismas columnas que el borrado lógico de <c>UnitOfWork</c>).
    /// Requiere transacción activa. Devuelve cuántas se borraron. Lo usan el borrado del borrador y el posteo (Task 6.4).
    /// </summary>
    Task<int> BorrarLineasAsync(Guid facturaVentaBorradorId, string usuario, CancellationToken cancellationToken = default);

    /// <summary>
    /// <c>FOR SHARE</c> de los socios indicados (vender-a y facturar-a), en orden de Id y sin repetir, ANTES de validarlos: un
    /// borrado concurrente del socio (que toma su fila <c>FOR UPDATE</c> antes de evaluar el uso) espera al commit del borrador y
    /// lo ve, o el borrador espera al borrado y ve el socio borrado. Requiere transacción activa. Orden global: documento/borrador
    /// → socios.
    /// </summary>
    Task BloquearSociosAsync(IEnumerable<Guid> socioNegocioIds, CancellationToken cancellationToken = default);
}
