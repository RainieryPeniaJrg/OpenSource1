/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using OpenSource1.Api.Infrastructure;
namespace OpenSource1.Parte3Tests.Integral;
public sealed class ApiErrorBoundaryTests
{
    [Theory]
    [InlineData(400)]
    [InlineData(413)]
    public async Task HttpRequestRejected_PreservesClientStatusWithoutRawDetail(int status)
    {
        var (handler,context)=Create("/api/ventas");
        await handler.TryHandleAsync(context,new BadHttpRequestException("private internal transport message",status),default);
        Assert.Equal(status,context.Response.StatusCode);
        context.Response.Body.Position=0;var body=await new StreamReader(context.Response.Body).ReadToEndAsync();
        Assert.DoesNotContain("private internal",body);
    }
    [Theory]
    [InlineData("/api/ventas")]
    [InlineData("/api/integracion/eventos")]
    public async Task NewFinancialOperations_NeverExposeExceptionDetail_EvenLocalDevelopment(string path)
    {
        var (handler,context)=Create(path);
        await handler.TryHandleAsync(context,new InvalidOperationException("private synthetic database failure"),default);
        Assert.Equal(500,context.Response.StatusCode);context.Response.Body.Position=0;
        Assert.DoesNotContain("private synthetic",await new StreamReader(context.Response.Body).ReadToEndAsync());
    }
    private static (GlobalExceptionHandler,DefaultHttpContext) Create(string path)
    {
        var provider=new ServiceCollection().AddLogging().AddProblemDetails().BuildServiceProvider();
        var environment=new Mock<IHostEnvironment>();environment.SetupGet(x=>x.EnvironmentName).Returns(Environments.Development);
        var context=new DefaultHttpContext();context.Request.Path=path;context.Response.Body=new MemoryStream();
        return (new(provider.GetRequiredService<IProblemDetailsService>(),environment.Object,NullLogger<GlobalExceptionHandler>.Instance),context);
    }
}
