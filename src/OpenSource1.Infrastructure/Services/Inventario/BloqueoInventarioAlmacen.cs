/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using OpenSource1.Application.Data;

namespace OpenSource1.Infrastructure.Services.Inventario;

/// <summary>
/// Bloqueo transaccional por almacén del libro de inventario (desviación de la Fase 4, pendiente de la Fase 3).
/// <see cref="RegistroMovimientosInventario.RegistrarAsync"/> lo toma en modo COMPARTIDO, después del de producto, para el
/// almacén de cada movimiento (dos registros no se esperan entre sí); el borrado de un almacén lo toma en modo EXCLUSIVO
/// antes de comprobar si tiene movimientos. Así nunca se escribe un movimiento en un almacén borrado.
/// <para>
/// Claves de advisory lock del inventario (ambas con <c>hashtextextended(..., 0)</c>, espacio de claves bigint único):
/// <list type="bullet">
/// <item>Producto (<see cref="BloqueoInventarioProducto"/>): <c>hashtextextended(productoId::text, 0)</c>.</item>
/// <item>Almacén (esta clase): <c>hashtextextended('almacen:' || almacenId::text, 0)</c>. El prefijo evita que la clave
/// de un almacén coincida con la de un producto aunque ambos Guid fueran iguales.</item>
/// </list>
/// Orden de adquisición para todo escritor: productos (en orden de Guid) y después almacenes; el borrado de almacén solo
/// toma su almacén, así que no hay ciclo posible.
/// </para>
/// <para>
/// Orden GLOBAL de locks de todo escritor del libro de inventario (Fase 4, posteo de un diario): lote -&gt; líneas
/// (<c>FOR UPDATE</c> de <c>LotesDiario</c>/<c>LineasDiario</c>) -&gt; productos (orden de Guid,
/// <see cref="BloqueoInventarioProducto"/>) -&gt; línea de serie (<c>FOR UPDATE</c> de
/// <c>IGeneradorNumeroDocumento</c>) -&gt; almacenes (esta clase, en modo compartido). El <c>FOR UPDATE</c> de la
/// línea de serie serializa, además, GLOBALMENTE todos los registros que usan esa misma serie (hoy, la única serie
/// de diarios, <c>DIARIO-INV</c>): por eso un test que quitara el prebloqueo de productos
/// (<c>IRegistroMovimientosInventario.BloquearProductosAsync</c>) del posteo no fallaría por interbloqueo entre dos
/// lotes de diario concurrentes que no comparten ningún producto (ya los serializa el número de la serie); ese
/// prebloqueo de productos sigue siendo necesario para el interbloqueo A/B-B/A DENTRO de un mismo posteo (líneas del
/// mismo lote sobre distintos productos) y para no colarse con otros escritores del maestro del producto (borrarlo,
/// cambiar su unidad base), que toman la misma clave.
/// </para>
/// </summary>
internal static class BloqueoInventarioAlmacen
{
    public const string SqlCompartido =
        "SELECT pg_advisory_xact_lock_shared(hashtextextended('almacen:' || @almacenId::text, 0))";

    public const string SqlExclusivo =
        "SELECT pg_advisory_xact_lock(hashtextextended('almacen:' || @almacenId::text, 0))";

    /// <summary>Modo compartido (registro de movimientos). Requiere transacción activa.</summary>
    public static Task AdquirirCompartidoAsync(IDbSession session, Guid almacenId, CancellationToken ct) =>
        AdquirirAsync(session, SqlCompartido, almacenId, ct);

    /// <summary>Modo exclusivo (borrado del almacén). Requiere transacción activa.</summary>
    public static Task AdquirirExclusivoAsync(IDbSession session, Guid almacenId, CancellationToken ct) =>
        AdquirirAsync(session, SqlExclusivo, almacenId, ct);

    private static async Task AdquirirAsync(IDbSession session, string sql, Guid almacenId, CancellationToken ct)
    {
        if (session.CurrentTransaction is null)
        {
            throw new InvalidOperationException("El bloqueo de inventario por almacén requiere una transacción activa.");
        }

        await session.Connection.ExecuteAsync(
            new CommandDefinition(sql, new { almacenId }, session.CurrentTransaction, cancellationToken: ct));
    }
}
