/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using OpenSource1.Application.Security;
using OpenSource1.Bootstrap;
using OpenSource1.Infrastructure.Data;
using OpenSource1.Infrastructure.Identity;
using OpenSource1.Parte3Tests.TestInfrastructure;

namespace OpenSource1.Parte3Tests.Seeding;

[Collection(Parte3Collection.Name)]
public sealed class SeedFailureTests(Parte3Fixture fixture)
{
    // Synthetic lab-only input, never an owner's credential.
    private const string Password = "SyntheticSeedOnly_2026Z";

    private ServiceProvider Services(Action<IServiceCollection> customize)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:DefaultConnection"] = fixture.Connection("seedapp_" + Guid.NewGuid().ToString("N")),
            ["ConnectionStrings:IdentityConnection"] = fixture.Connection("seedid_" + Guid.NewGuid().ToString("N")),
            ["Jwt:SigningKey"] = "SyntheticSeedFixture_NotAProductionSecret_2026"
        }).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(config);
        services.AddLogging();
        services.AddHttpContextAccessor();
        services.AddApplicationData(config);
        services.AddApplicationIdentity(config);
        services.AddDataProtection().UseEphemeralDataProtectionProvider();
        services.AddSingleton<BootstrapRunner>();
        customize(services);
        return services.BuildServiceProvider();
    }

    private static async Task Migrate(ServiceProvider services)
    {
        var report = await services.GetRequiredService<BootstrapRunner>().RunAsync(new("migrate", "test"), CancellationToken.None);
        Assert.True(report.Success, string.Join(';', report.Stages));
    }

    private static IdentitySeedHostedService Seeder(ServiceProvider services) => new(
        services.GetRequiredService<IServiceScopeFactory>(),
        Options.Create(new UserSeedOptions { Enabled = true, DefaultPassword = Password }),
        NullLogger<IdentitySeedHostedService>.Instance);

    [Fact]
    public async Task FalloAsignarRol_NoAnunciaListo_NiConfirmaCambiosPendientesAlCrearOtroUsuario()
    {
        var validator = new RejectAdminUpdate();
        await using var services = Services(s => s.AddSingleton<IUserValidator<Usuario>>(validator));
        await Migrate(services);
        await using (var scope = services.CreateAsyncScope())
        {
            var manager = scope.ServiceProvider.GetRequiredService<UserManager<Usuario>>();
            var created = await manager.CreateAsync(new Usuario
            {
                UserName = "admin", Email = "admin@seed-lab.invalid", FullName = "Synthetic lab administrator",
                EmailConfirmed = true, IsActive = true
            }, Password);
            Assert.True(created.Succeeded);
        }
        validator.Enabled = true;
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Seeder(services).StartAsync(CancellationToken.None));
        Assert.Contains("LabRoleUpdateRejected", error.Message);
        Assert.DoesNotContain(Password, error.ToString());
        await using var verify = services.CreateAsyncScope();
        var users = verify.ServiceProvider.GetRequiredService<UserManager<Usuario>>();
        Assert.Empty(await users.GetRolesAsync((await users.FindByNameAsync("admin"))!));
        Assert.Equal(1, await verify.ServiceProvider.GetRequiredService<AppIdentityDbContext>().Users.CountAsync());
    }

    [Fact]
    public async Task FalloCrearRol_NoCreaUsuarios_NiOcultaLaCausaDeIdentity()
    {
        await using var services = Services(s => s.AddSingleton<IRoleValidator<IdentityRole>, RejectAdministratorRole>());
        await Migrate(services);
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => Seeder(services).StartAsync(CancellationToken.None));
        Assert.Contains("LabRoleRejected", error.Message);
        Assert.DoesNotContain(Password, error.ToString());
        await using var verify = services.CreateAsyncScope();
        Assert.Equal(0, await verify.ServiceProvider.GetRequiredService<AppIdentityDbContext>().Users.CountAsync());
    }

    private sealed class RejectAdminUpdate : IUserValidator<Usuario>
    {
        public bool Enabled { get; set; }
        public Task<IdentityResult> ValidateAsync(UserManager<Usuario> manager, Usuario user) => Task.FromResult(
            Enabled && user.UserName == "admin"
                ? IdentityResult.Failed(new IdentityError { Code = "LabRoleUpdateRejected", Description = "Synthetic lab refusal" })
                : IdentityResult.Success);
    }

    private sealed class RejectAdministratorRole : IRoleValidator<IdentityRole>
    {
        public Task<IdentityResult> ValidateAsync(RoleManager<IdentityRole> manager, IdentityRole role) => Task.FromResult(
            role.Name == ApplicationRoles.Administrator
                ? IdentityResult.Failed(new IdentityError { Code = "LabRoleRejected", Description = "Synthetic lab refusal" })
                : IdentityResult.Success);
    }
}
