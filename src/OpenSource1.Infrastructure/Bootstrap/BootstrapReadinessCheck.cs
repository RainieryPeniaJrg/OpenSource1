/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using OpenSource1.Application.Security;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Core.Enums;

namespace OpenSource1.Infrastructure.Bootstrap;

/// <summary>Read-only readiness: actual schema and base seed, independent of RabbitMQ availability.</summary>
public sealed class BootstrapReadinessCheck(IServiceScopeFactory scopes, DatabaseProvisioner provisioner, IConfiguration configuration) : IHealthCheck
{
    public Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken cancellationToken = default) =>
        CheckProfileAsync(configuration["Bootstrap:Profile"] ?? "base", cancellationToken);

    public async Task<HealthCheckResult> CheckProfileAsync(string profile, CancellationToken cancellationToken = default)
    {
        if (profile is not ("base" or "demo" or "test")) return HealthCheckResult.Unhealthy("profile_invalid");
        try
        {
            await provisioner.EnsureAsync(false, cancellationToken);
            await using var scope = scopes.CreateAsyncScope();
            var application = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
            var identity = scope.ServiceProvider.GetRequiredService<AppIdentityDbContext>();
            if (!await application.Database.CanConnectAsync(cancellationToken) || !await identity.Database.CanConnectAsync(cancellationToken))
                return HealthCheckResult.Unhealthy("databases_unavailable");
            if (application.Database.HasPendingModelChanges() || identity.Database.HasPendingModelChanges()
                || (await application.Database.GetPendingMigrationsAsync(cancellationToken)).Any()
                || (await identity.Database.GetPendingMigrationsAsync(cancellationToken)).Any())
                return HealthCheckResult.Unhealthy("schema_pending");
            if (!await application.UnidadesMedida.AnyAsync(cancellationToken)
                || !await application.CategoriasProducto.AnyAsync(cancellationToken)
                || await identity.Roles.CountAsync(r => ApplicationRoles.All.Contains(r.Name!), cancellationToken) != ApplicationRoles.All.Length
                || !await identity.Users.AnyAsync(u => u.UserName == "admin" && u.IsActive && u.PasswordHash != null, cancellationToken))
                return HealthCheckResult.Unhealthy("base_data_missing");
            await application.Database.OpenConnectionAsync(cancellationToken);
            await using var journal = application.Database.GetDbConnection().CreateCommand();
            journal.CommandText = """
                SELECT EXISTS(SELECT 1 FROM "BootstrapSeedOperations"
                WHERE "Profile"='base' AND "Version"=1 AND "OperationId"='verified' AND "Status"='complete')
                """;
            if (!(bool)(await journal.ExecuteScalarAsync(cancellationToken))!)
                return HealthCheckResult.Unhealthy("bootstrap_not_verified");
            if (profile != "base")
            {
                journal.CommandText = """
                    SELECT EXISTS(SELECT 1 FROM "BootstrapSeedOperations"
                    WHERE "Profile"='demo' AND "Version"=1 AND "OperationId"='verified' AND "Status"='complete')
                    """;
                if (!(bool)(await journal.ExecuteScalarAsync(cancellationToken))!)
                    return HealthCheckResult.Unhealthy("demo_not_verified");
                if (!await application.SociosNegocio.AnyAsync(p => p.Id == SeedManifest.Client
                        && p.Bloqueado == BloqueoSocioNegocio.Ninguno && p.GrupoClienteContableId != null, cancellationToken)
                    || !await application.Productos.AnyAsync(p => p.Id == SeedManifest.Product
                        && p.Bloqueado == BloqueoProducto.Ninguno && p.PrecioVenta > 0 && p.GrupoInventarioId != null, cancellationToken)
                    || !await application.RegistrosDiario.AnyAsync(p => p.LoteDiarioId == SeedManifest.Batch, cancellationToken))
                    return HealthCheckResult.Unhealthy("demo_data_invalid");
            }
            return HealthCheckResult.Healthy("bootstrap_verified");
        }
        catch (OperationCanceledException) { return HealthCheckResult.Unhealthy("readiness_timeout"); }
        catch (Exception) { return HealthCheckResult.Unhealthy("readiness_failed"); }
    }
}
