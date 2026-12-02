/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Dapper;
using Npgsql;

namespace OpenSource1.SmokeTests.TestInfrastructure;

/// <summary>
/// Pruebas de bloqueos contra Postgres real: espera a que alguna sesión quede bloqueada por la sesión <c>pid</c> que retiene el
/// bloqueo, sin depender de una demora fija (en frío, una tarea podía arrancar después del commit y la prueba pasar o fallar por
/// tiempos). Si la tarea termina antes de quedar bloqueada, no respetó el bloqueo: la prueba falla.
/// </summary>
internal static class EsperaBloqueo
{
    public static async Task EsperarBloqueadaPorAsync(string connectionString, int pid, Task tarea, string mensaje)
    {
        await using var monitor = new NpgsqlConnection(connectionString);
        await monitor.OpenAsync();
        var limite = DateTime.UtcNow.AddSeconds(15);
        while (DateTime.UtcNow < limite)
        {
            if (await monitor.ExecuteScalarAsync<bool>(
                    "SELECT EXISTS (SELECT 1 FROM pg_stat_activity WHERE @Pid = ANY(pg_blocking_pids(pid)))", new { Pid = pid }))
            {
                return;
            }

            Assert.False(tarea.IsCompleted, $"{mensaje} (terminó sin esperar el bloqueo{(tarea.Exception is { } ex ? $": {ex.InnerException?.Message}" : "")}).");
            await Task.Delay(50);
        }

        Assert.Fail($"{mensaje} (no llegó a esperar el bloqueo).");
    }
}
