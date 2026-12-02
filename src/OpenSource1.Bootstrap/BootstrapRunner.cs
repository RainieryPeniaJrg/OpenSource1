/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.DependencyInjection;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;
using Npgsql;
using OpenSource1.Infrastructure.Bootstrap;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;

namespace OpenSource1.Bootstrap;

public sealed class BootstrapRunner(IServiceScopeFactory scopeFactory, DatabaseProvisioner provisioner,
    ILogger<BootstrapRunner> logger)
{
    public async Task<BootstrapReport> RunAsync(BootstrapRequest request, CancellationToken cancellationToken)
    {
        if (request.Profile is not ("base" or "demo" or "test") || request.Mode is not ("migrate" or "seed" or "verify"))
            return new(false, [new("request", "failed", Cause: "invalid_mode_or_profile")]);
        if (request.Mode == "seed")
        {
            await using var seedScope = scopeFactory.CreateAsyncScope();
            var profile = Enum.Parse<SeedProfile>(request.Profile, true);
            var report = await seedScope.ServiceProvider.GetRequiredService<SeedCoordinator>().RunAsync(profile, cancellationToken);
            return new(report.Success, report.Stages.Select(s => new BootstrapStage(s.Name, "complete",
                $"created={s.Created};existing={s.Existing}")).Concat(report.Success ? [] : new[] { new BootstrapStage("seed", "failed", Cause: report.Cause) }).ToArray());
        }
        var stages = new List<BootstrapStage>();
        var stage = "exclusive-lock";
        try
        {
            return await provisioner.ExclusiveAsync(async ct =>
            {
                stage = "tcp-databases";
                await provisioner.EnsureAsync(request.Mode == "migrate", ct);
                stages.Add(new(stage, "complete"));
                await using var scope = scopeFactory.CreateAsyncScope();
                if (request.Mode == "migrate")
                {
                    stage = "application-migrate";
                    var application = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
                    await DatabaseMigrationExecutor.MigrateWithRecoveryAsync(application.Database, false, logger, ct);
                    stages.Add(new(stage, "complete", (await application.Database.GetAppliedMigrationsAsync(ct)).LastOrDefault()));
                    stage = "identity-migrate";
                    var identity = scope.ServiceProvider.GetRequiredService<AppIdentityDbContext>();
                    await DatabaseMigrationExecutor.MigrateWithRecoveryAsync(identity.Database, false, logger, ct);
                    stages.Add(new(stage, "complete", (await identity.Database.GetAppliedMigrationsAsync(ct)).LastOrDefault()));
                }
                else
                {
                    stage = "readiness";
                    var check = scope.ServiceProvider.GetRequiredService<BootstrapReadinessCheck>();
                    var result = await check.CheckProfileAsync(request.Profile, ct);
                    if (result.Status != HealthStatus.Healthy)
                    {
                        stages.Add(new(stage, "failed", Cause: result.Description));
                        return new BootstrapReport(false, stages);
                    }
                    stages.Add(new(stage, "complete"));
                }
                return new BootstrapReport(true, stages);
            }, cancellationToken);
        }
        catch (Exception error)
        {
            var cause = error switch
            {
                OperationCanceledException => "cancelled_or_timeout",
                PostgresException postgres => "postgres_" + postgres.SqlState,
                InvalidOperationException pending when DatabaseMigrationExecutor.IsPendingModelChangesException(pending) => "model_pending",
                _ => "bootstrap_failed"
            };
            stages.Add(new(stage, "failed", Cause: cause));
            return new(false, stages);
        }
    }
}
