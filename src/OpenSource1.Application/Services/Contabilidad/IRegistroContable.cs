/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using OpenSource1.Core.Common;

namespace OpenSource1.Application.Services.Contabilidad;

/// <summary>
/// Escritor ÚNICO del libro contable (<c>MovimientosContables</c> + <c>RegistrosContables</c>, Task 5.5), mismo papel que
/// <c>IRegistroMovimientosInventario</c> en inventario. El batch de costo (Task 5.6) y la facturación (Fase 6) escriben en la
/// contabilidad solo a través de este servicio.
/// </summary>
public interface IRegistroContable
{
    /// <summary>
    /// Requiere transacción activa. No hace commit. Rechaza sin escribir: sin líneas, importe 0 en una línea, &gt;4 decimales,
    /// cuenta inexistente/no Posteo/bloqueada, SUM(Importe) &lt;&gt; 0 (<c>contabilidad.asiento_descuadrado</c> con el
    /// descuadre). Tras insertar vuelve a comprobar el cuadre con <c>SELECT SUM</c>; si no es 0 lanza una excepción (el
    /// llamador no debe confirmar: su transacción se deshace entera). Numera con la serie <c>CONTAB</c> (sin huecos: un
    /// fallo no consume número porque todo se deshace con la transacción del llamador).
    /// </summary>
    Task<Result<AsientoRegistrado>> RegistrarAsync(AsientoContable asiento, CancellationToken ct = default);
}
