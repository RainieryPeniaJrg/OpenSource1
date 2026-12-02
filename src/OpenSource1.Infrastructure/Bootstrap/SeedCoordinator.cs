/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using OpenSource1.Application.Security;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;

namespace OpenSource1.Infrastructure.Bootstrap;

public sealed class SeedCoordinator(IServiceScopeFactory scopes, DatabaseProvisioner provisioner)
{
    public async Task<SeedReport> RunAsync(SeedProfile profile, CancellationToken ct)
    {
        var stages = new List<SeedStage>();
        var stage = "preflight";
        try
        {
            return await provisioner.ExclusiveAsync(async token =>
            {
                await provisioner.EnsureAsync(false, token);
                await using var scope = scopes.CreateAsyncScope();
                var db = scope.ServiceProvider.GetRequiredService<ApplicationDbContext>();
                var identity = scope.ServiceProvider.GetRequiredService<AppIdentityDbContext>();
                if ((await db.Database.GetPendingMigrationsAsync(token)).Any()
                    || (await identity.Database.GetPendingMigrationsAsync(token)).Any())
                    throw new InvalidOperationException("schema_pending");
                var options = scope.ServiceProvider.GetRequiredService<IOptions<UserSeedOptions>>().Value;
                if (!options.Enabled || string.IsNullOrWhiteSpace(options.DefaultPassword) || options.DefaultPassword.Length > 1024)
                    throw new InvalidOperationException("private_seed_configuration_required");
                var manager = scope.ServiceProvider.GetRequiredService<UserManager<Usuario>>();
                foreach (var validator in manager.PasswordValidators)
                    if (!(await validator.ValidateAsync(manager, new Usuario { UserName = "admin" }, options.DefaultPassword)).Succeeded)
                        throw new InvalidOperationException("private_seed_configuration_invalid");
                stage = "catalogs";
                stages.Add(await scope.ServiceProvider.GetRequiredService<BaseCatalogSeeder>().RunAsync(token));
                stage = "identity";
                var count = await identity.Users.CountAsync(token);
                var seed = new IdentitySeedHostedService(scopes, Options.Create(new UserSeedOptions
                    { Enabled = true, DefaultPassword = options.DefaultPassword, ResetPasswords = false }),
                    scope.ServiceProvider.GetRequiredService<ILogger<IdentitySeedHostedService>>());
                await seed.SeedAsync(profile != SeedProfile.Base, token);
                stages.Add(new("identity", await identity.Users.CountAsync(token) - count, count));
                var admin = await identity.Users.SingleOrDefaultAsync(u => u.UserName == "admin" && u.IsActive, token);
                if (admin is null || admin.PasswordHash is null || await identity.Roles.CountAsync(r => ApplicationRoles.All.Contains(r.Name!), token) != 4
                    || !await scope.ServiceProvider.GetRequiredService<UserManager<Usuario>>().IsInRoleAsync(admin, ApplicationRoles.Administrator))
                    throw new InvalidOperationException("identity_incomplete");
                if (profile != SeedProfile.Base)
                {
                    stage = "demo";
                    stages.Add(await scope.ServiceProvider.GetRequiredService<DemoDataSeeder>().RunAsync(token));
                }
                stage = "verification";
                await new SeedOperationStore(db).CompleteAsync("base", "verified", token);
                if (profile != SeedProfile.Base) await new SeedOperationStore(db).CompleteAsync("demo", "verified", token);
                var verified = await scope.ServiceProvider.GetRequiredService<BootstrapReadinessCheck>()
                    .CheckProfileAsync(profile == SeedProfile.Base ? "base" : "demo", token);
                if (verified.Status != HealthStatus.Healthy) throw new InvalidOperationException("seed_verification_failed");
                return new SeedReport(true, stages);
            }, ct);
        }
        catch (Exception error)
        {
            return new(false, stages, error is OperationCanceledException ? "cancelled_or_timeout"
                : $"seed_{stage}_failed_{error.GetType().Name}");
        }
    }
}
