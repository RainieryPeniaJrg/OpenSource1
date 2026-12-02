/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
using System.Security.Cryptography;
using System.Text.Json.Serialization;

namespace OpenSource1.Cliente.Security;

/// <summary>Server memory only. Never place this object in a browser authentication ticket.</summary>
public sealed record ClienteSession(string Handle, string UserId, [property: JsonIgnore] string AccessToken, DateTimeOffset ExpiresAtUtc)
{
    public override string ToString() => nameof(ClienteSession);
}
public sealed class ClienteRotationConflictException : Exception { }
public sealed class ClienteVaultFullException : Exception { }

/// <summary>Single-replica, bounded, absolute-expiry session vault. All transitions share one lock.</summary>
public sealed class ClienteSessionVault : IDisposable
{
    private readonly TimeProvider clock;
    private readonly object gate = new();
    private readonly Dictionary<string,ClienteSession> entries = new(StringComparer.Ordinal);
    private readonly ITimer cleanup;
    public ClienteSessionVault(TimeProvider clock)
    {
        this.clock=clock;
        cleanup=clock.CreateTimer(_=> { lock(gate) Purge(); },null,TimeSpan.FromMinutes(1),TimeSpan.FromMinutes(1));
    }
    public ClienteSession Rotate(string? oldHandle,string userId,string token,DateTimeOffset expiresAtUtc)
    {
        if(string.IsNullOrWhiteSpace(userId)||string.IsNullOrWhiteSpace(token)||expiresAtUtc<=clock.GetUtcNow())
            throw new ArgumentException("Invalid session.");
        lock(gate)
        {
            Purge();
            if(oldHandle is not null && !entries.ContainsKey(oldHandle)) throw new ClienteRotationConflictException();
            if(oldHandle is null && entries.Count>=10000) throw new ClienteVaultFullException();
            string handle;
            do { handle=Convert.ToHexString(RandomNumberGenerator.GetBytes(32)); } while(entries.ContainsKey(handle));
            var session=new ClienteSession(handle,userId,token,expiresAtUtc);
            if(oldHandle is not null) entries.Remove(oldHandle);
            entries.Add(handle,session);
            return session;
        }
    }
    public bool TryGet(string handle,string userId,out ClienteSession? session)
    {
        lock(gate)
        {
            session=null;
            if(!entries.TryGetValue(handle,out var value)) return false;
            if(value.ExpiresAtUtc<=clock.GetUtcNow()) { entries.Remove(handle);return false; }
            if(!string.Equals(value.UserId,userId,StringComparison.Ordinal)) return false;
            session=value;return true;
        }
    }
    public void Remove(string handle,string userId)
    {
        lock(gate) if(entries.TryGetValue(handle,out var entry)&&string.Equals(entry.UserId,userId,StringComparison.Ordinal)) entries.Remove(handle);
    }
    private void Purge()
    {
        var now=clock.GetUtcNow();
        foreach(var key in entries.Where(x=>x.Value.ExpiresAtUtc<=now).Select(x=>x.Key).ToArray()) entries.Remove(key);
    }
    public void Dispose() => cleanup.Dispose();
}
