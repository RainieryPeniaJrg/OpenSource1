/*
Unless explicitly acquired and licensed from Licensor under another license, the contents of this file are subject to the Reciprocal Public License ("RPL") Version 1.5, or subsequent versions as allowed by the RPL, and You may not copy or use this file in either source code or executable form, except in compliance with the terms and conditions of the RPL.

All software distributed under the RPL is provided strictly on an "AS IS" basis, WITHOUT WARRANTY OF ANY KIND, EITHER EXPRESS OR IMPLIED, AND LICENSOR HEREBY DISCLAIMS ALL SUCH WARRANTIES, INCLUDING WITHOUT LIMITATION, ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, QUIET ENJOYMENT, OR NON-INFRINGEMENT. See the RPL for specific language governing rights and limitations under the RPL.
*/
namespace OpenSource1.AmpliacionTests.TestInfrastructure;

/// <summary>Owned logical UTC/timers. Real UTC anchor also keeps CookieContainer's wall-clock expiry valid.</summary>
public sealed class ClienteTestClock : TimeProvider
{
    private readonly object gate=new();
    private DateTimeOffset now=DateTimeOffset.UtcNow;
    private readonly List<ClockTimer> timers=[];
    public override DateTimeOffset GetUtcNow(){lock(gate)return now;}
    public override ITimer CreateTimer(TimerCallback callback,object? state,TimeSpan dueTime,TimeSpan period)
    {
        lock(gate){var timer=new ClockTimer(this,callback,state);timers.Add(timer);timer.Change(dueTime,period);return timer;}
    }
    public void Advance(TimeSpan duration)
    {
        if(duration<TimeSpan.Zero)throw new ArgumentOutOfRangeException(nameof(duration));
        ClockTimer[] ready;
        lock(gate){now+=duration;ready=timers.Where(x=>x.Due<=now).ToArray();foreach(var timer in ready)timer.Due=timer.Period==Timeout.InfiniteTimeSpan?DateTimeOffset.MaxValue:now+timer.Period;}
        foreach(var timer in ready)timer.Callback(timer.State);
    }
    private sealed class ClockTimer(ClienteTestClock owner,TimerCallback callback,object? state):ITimer
    {
        public TimerCallback Callback{get;}=callback;public object? State{get;}=state;
        public DateTimeOffset Due{get;set;}=DateTimeOffset.MaxValue;public TimeSpan Period{get;private set;}
        private bool disposed;
        public bool Change(TimeSpan dueTime,TimeSpan period)
        {
            lock(owner.gate){if(disposed)return false;Period=period;Due=dueTime==Timeout.InfiniteTimeSpan?DateTimeOffset.MaxValue:owner.now+dueTime;return true;}
        }
        public void Dispose(){lock(owner.gate){disposed=true;owner.timers.Remove(this);}}
        public ValueTask DisposeAsync(){Dispose();return ValueTask.CompletedTask;}
    }
}
