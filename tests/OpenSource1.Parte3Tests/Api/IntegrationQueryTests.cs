/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.Extensions.DependencyInjection;
using OpenSource1.Application.Integration;
using OpenSource1.Application.Integration.Queries;
using OpenSource1.Parte3Tests.TestInfrastructure;
namespace OpenSource1.Parte3Tests.Operations;

[Collection(Parte3Collection.Name)]
public sealed class IntegrationQueryTests(Parte3Fixture fixture)
{
    [Fact]
    public async Task ConsultaBaseVacia_DevuelvePaginaVacia_SinEscribir()
    {
        await using var lab = new Parte3Database(fixture); await lab.MigrateAsync();
        await using var scope = lab.Services.CreateAsyncScope();
        var result = await scope.ServiceProvider.GetRequiredService<IIntegracionConsultas>()
            .ConsultarAsync(new IntegracionFiltro(), CancellationToken.None);
        Assert.Equal(0, result.Total); Assert.Empty(result.Items);
    }
}
