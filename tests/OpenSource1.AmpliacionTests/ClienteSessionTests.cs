/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
extern alias ClienteApp;
using S = ClienteApp::OpenSource1.Cliente.Security;
using OpenSource1.AmpliacionTests.TestInfrastructure;
using C = ClienteApp::OpenSource1.Cliente.Services;
using System.Net;
using System.Net.Http.Json;

namespace OpenSource1.AmpliacionTests;

[Collection("AmpliacionSerial")]
public sealed class ClienteSessionTests
{
    [Fact]
    public async Task ConcurrentRotationAndLogoutNeverCrossUsers()
    {
        var clock=new ClienteTestClock(); using var vault=new S.ClienteSessionVault(clock);
        var old=vault.Rotate(null,"A","synthetic-A",clock.GetUtcNow().AddHours(1));
        Assert.True(vault.TryGet(old.Handle,"A",out _));
        Assert.False(vault.TryGet(old.Handle,"B",out var wrongUserSession)); Assert.Null(wrongUserSession);
        using var start=new Barrier(3);
        S.ClienteSession? b=null,c=null; int conflicts=0;
        Task Race(string user,Action<S.ClienteSession> save)=>Task.Run(()=>{
            start.SignalAndWait();
            try { save(vault.Rotate(old.Handle,user,"synthetic-"+user,clock.GetUtcNow().AddHours(1))); }
            catch(S.ClienteRotationConflictException) { Interlocked.Increment(ref conflicts); }
        });
        var t1=Race("B",x=>b=x);var t2=Race("C",x=>c=x);start.SignalAndWait();await Task.WhenAll(t1,t2);
        Assert.Equal(1,conflicts); var replacement=b??c; Assert.NotNull(replacement);
        Assert.True(old.Handle!=replacement.Handle); Assert.False(vault.TryGet(old.Handle,"A",out _));
        Assert.False(vault.TryGet(replacement.Handle,"A",out _));
        vault.Remove(replacement.Handle,"A");Assert.True(vault.TryGet(replacement.Handle,replacement.UserId,out _));
        vault.Remove(replacement.Handle,replacement.UserId);Assert.False(vault.TryGet(replacement.Handle,replacement.UserId,out _));
        var anonymousA=vault.Rotate(null,"A","synthetic-A",clock.GetUtcNow().AddHours(1));
        var anonymousB=vault.Rotate(null,"B","synthetic-B",clock.GetUtcNow().AddHours(1));
        Assert.True(anonymousA.Handle!=anonymousB.Handle);
        Assert.True(anonymousA.ToString()==nameof(S.ClienteSession));
        Assert.True(Convert.FromHexString(anonymousA.Handle).Length==32);
        var allStarted=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var release=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);int requests=0,wrong=0;
        using var transport=new Messages(async request=>{
            var user=request.RequestUri!.Query.Contains("codigo=A")?"A":"B";
            if(Interlocked.Increment(ref requests)==400)allStarted.SetResult();
            await release.Task;
            if(request.Headers.Authorization?.Scheme!="Bearer"||request.Headers.Authorization.Parameter!="synthetic-"+user)Interlocked.Increment(ref wrong);
            return new(HttpStatusCode.OK){Content=JsonContent.Create(new{items=Array.Empty<object>(),pagina=1,tamanoPagina=20,total=0,totalPaginas=0})};
        });
        var api=new C.ClienteApiClient(new HttpClient(transport){Timeout=Timeout.InfiniteTimeSpan},TimeProvider.System);
        var messages=Enumerable.Range(0,400).Select(i=>{
            var entry=i%2==0?anonymousA:anonymousB;Assert.True(vault.TryGet(entry.Handle,entry.UserId,out var validated));
            return api.CatalogoAsync(validated!,new(Codigo:entry.UserId),default);
        }).ToArray();
        await allStarted.Task.WaitAsync(TimeSpan.FromSeconds(5));
        await Task.Run(()=>vault.Remove(anonymousA.Handle,"A"));release.SetResult();var completed=await Task.WhenAll(messages);
        Assert.All(completed,result=>Assert.Equal(200,result.Status));
        Assert.Equal(400,requests);Assert.Equal(0,wrong);Assert.False(vault.TryGet(anonymousA.Handle,"A",out _));Assert.True(vault.TryGet(anonymousB.Handle,"B",out _));
        using var race=new Barrier(3);var racing=vault.Rotate(null,"A","synthetic-A",clock.GetUtcNow().AddHours(1));
        S.ClienteSession? rotated=null;
        var rotate=Task.Run(()=>{race.SignalAndWait();try{rotated=vault.Rotate(racing.Handle,"B","synthetic-B",clock.GetUtcNow().AddHours(1));}catch(S.ClienteRotationConflictException){}});
        var remove=Task.Run(()=>{race.SignalAndWait();vault.Remove(racing.Handle,"A");});race.SignalAndWait();await Task.WhenAll(rotate,remove);
        Assert.False(vault.TryGet(racing.Handle,"A",out _));
        if(rotated is not null){Assert.True(vault.TryGet(rotated.Handle,"B",out _));Assert.False(vault.TryGet(rotated.Handle,"A",out _));}
    }
    private sealed class Messages(Func<HttpRequestMessage,Task<HttpResponseMessage>> send):HttpMessageHandler
    {protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage r,CancellationToken ct)=>send(r);}

    [Fact]
    public void AbsoluteExpiryRestartAndBoundedVault()
    {
        var clock=new ClienteTestClock();using var vault=new S.ClienteSessionVault(clock);
        var entry=vault.Rotate(null,"A","synthetic",clock.GetUtcNow().AddMinutes(1));
        clock.Advance(TimeSpan.FromSeconds(59));Assert.True(vault.TryGet(entry.Handle,"A",out _));
        clock.Advance(TimeSpan.FromSeconds(1));
        // Observe background retention directly without exporting any entry/handle/token values.
        var state=typeof(S.ClienteSessionVault).GetFields(System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).Single(x=>x.FieldType==typeof(Dictionary<string,S.ClienteSession>)).GetValue(vault);
        var retainedCount=((System.Collections.IDictionary)state!).Count;Assert.Equal(0,retainedCount);
        Assert.False(vault.TryGet(entry.Handle,"A",out _));
        using var restart=new S.ClienteSessionVault(clock);Assert.False(restart.TryGet(entry.Handle,"A",out _));
        var entries=Enumerable.Range(0,10000).Select(i=>vault.Rotate(null,"A"+i,"synthetic",clock.GetUtcNow().AddMinutes(1))).ToArray();
        Assert.Throws<S.ClienteVaultFullException>(()=>vault.Rotate(null,"overflow","synthetic",clock.GetUtcNow().AddHours(1)));
        Assert.True(vault.TryGet(entries[0].Handle,entries[0].UserId,out _));
        clock.Advance(TimeSpan.FromMinutes(1));
        Assert.NotNull(vault.Rotate(null,"purged","synthetic",clock.GetUtcNow().AddMinutes(1)));
    }

    [Fact]
    public void InvalidRotationNeverConsumesAnotherLiveSession()
    {
        var clock=new ClienteTestClock();using var vault=new S.ClienteSessionVault(clock);
        var active=vault.Rotate(null,"A","synthetic",clock.GetUtcNow().AddMinutes(30));
        Assert.Throws<ArgumentException>(()=>vault.Rotate(active.Handle,"","synthetic",clock.GetUtcNow().AddMinutes(30)));
        Assert.Throws<ArgumentException>(()=>vault.Rotate(active.Handle,"B","",clock.GetUtcNow().AddMinutes(30)));
        Assert.Throws<ArgumentException>(()=>vault.Rotate(active.Handle,"B","synthetic",clock.GetUtcNow()));
        Assert.True(vault.TryGet(active.Handle,"A",out _));
    }

    [Fact]
    public void ReturnUrlStaysInsideClientSegment()
    {
        foreach(var bad in new[]{"https://evil.invalid/cliente/","//evil.invalid/","/cliente\\x","/cliente//x","/cliente/../account","/cliente/%2f%2fother","/cliente/%252fother","/cliente/%2e%2e/account","/clientes/","/clientex/","/cliente/#x","/cliente/\r\nx"})
            Assert.True(S.ClienteReturnUrl.Normalize(bad)=="/cliente/");
        Assert.Equal("/cliente/?nombre=A%20B&pagina=2",S.ClienteReturnUrl.Normalize("/cliente/?nombre=A%20B&pagina=2"));
        Assert.Equal("/cliente/productos/11111111-1111-1111-1111-111111111111?returnUrl=%2Fcliente%2F",S.ClienteReturnUrl.Normalize("/cliente/productos/11111111-1111-1111-1111-111111111111?returnUrl=%2Fcliente%2F"));
        Assert.Equal("/cliente/",S.ClienteReturnUrl.Normalize("/cliente"));
    }
}
