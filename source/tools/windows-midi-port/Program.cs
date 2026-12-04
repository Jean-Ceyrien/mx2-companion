// MX2MidiPort: owns the "MX2 for djay" MIDI port on Windows 11 25H2+ without third-party drivers.
// Creates one in-box Windows MIDI Services loopback pair:
//   A "MX2 for djay"  - djay's side (the mapping's endpointName). Companion never opens it.
//   B "MX2 Companion" - Companion's side, opened by the Python transport through WinMM.
// Prints one JSON line when ready, keeps the pair while stdin stays open, removes it on EOF.
// Opening side A from two apps breaks the B -> A direction (measured 2026-12-03), hence the split.
//
// Adapted from the Windows MIDI probes (windows/midi-probe, windows/loopback-probe) of S4 MK3 Bridge
// for Djay Pro, https://github.com/jtoronto/S4MK3-HID-MIDI-BRIDGE
// Copyright (c) 2026 Joseph Toronto, MIT License: see distribution/licenses/MIT-S4MK3-HID-MIDI-BRIDGE.txt.
using System.Runtime.InteropServices;
using System.Text.Json;
using Windows.Devices.Midi2;
using Windows.Devices.Midi2.Transports.Loopback;

const string DjayName = "MX2 for djay", CompanionName = "MX2 Companion";
const string DjayId = "MX2DJAYA", CompanionId = "MX2COMPB";

static void Emit(string evt, object? data = null) =>
    Console.WriteLine(JsonSerializer.Serialize(new { @event = evt, data }));

try
{
    if (!OperatingSystem.IsWindowsVersionAtLeast(10, 0, 26200))
        throw new PlatformNotSupportedException("Windows 11 25H2 or later is required for the built-in MIDI port.");
    if (!MidiApi.EnsureServiceAvailable() || !MidiLoopbackManager.IsTransportAvailable)
        throw new InvalidOperationException("Windows MIDI Services loopback is unavailable on this PC.");
    if (args.Contains("--self-test")) { Emit("self-test", new { ok = true }); return 0; }

    // A pair left by a crashed Companion is ours: remove it. Any other endpoint with the djay name is not.
    foreach (var entry in MidiLoopbackManager.GetActiveLoopbackEntries())
    {
        var ours = entry.EndpointA.EndpointDeviceId.Contains(DjayId, StringComparison.OrdinalIgnoreCase);
        if (ours) Remove(entry.AssociationId);
        else if (entry.EndpointA.Name == DjayName || entry.EndpointB.Name == DjayName)
            throw new InvalidOperationException("Another app already provides a port named MX2 for djay.");
    }
    for (var wait = 0; wait < 50 && (Winmm.Find(true, DjayName) || Winmm.Find(false, DjayName)); wait++)
        Thread.Sleep(100); // a removed stale pair leaves WinMM asynchronously
    if (Winmm.Find(true, DjayName) || Winmm.Find(false, DjayName))
        throw new InvalidOperationException("Another MIDI port named MX2 for djay exists (loopMIDI, LoopBe...). Remove it, then connect again.");

    var created = MidiLoopbackManager.CreateTransientLoopback(new MidiLoopbackCreationConfig(
        new MidiLoopbackEndpointDefinition(DjayName, "MX2 Companion port for djay", DjayId) { CreateOnlyUmpEndpoint = false },
        new MidiLoopbackEndpointDefinition(CompanionName, "MX2 Companion bridge side", CompanionId) { CreateOnlyUmpEndpoint = false }));
    if (!created.Success)
        throw new InvalidOperationException("Could not create the MIDI port: " + created.ErrorMessage);
    var association = created.CreatedLoopbackEntry.AssociationId;
    try
    {
        // WinMM publishes the legacy ports asynchronously.
        var deadline = DateTime.UtcNow.AddSeconds(15);
        while (!(Winmm.Find(true, CompanionName) && Winmm.Find(false, CompanionName) && Winmm.Find(false, DjayName)))
        {
            if (DateTime.UtcNow > deadline) throw new TimeoutException("Windows did not publish the MIDI port in time.");
            Thread.Sleep(100);
        }
        Emit("ready", new { djay = DjayName, companion = CompanionName });
        while (Console.In.ReadLine() is not null) { } // lifetime = Companion's pipe
    }
    finally
    {
        Remove(association);
        Emit("removed");
    }
    return 0;
}
catch (Exception error)
{
    Emit("error", new { message = error.Message });
    return 2;
}

static void Remove(Guid association)
{
    var removal = MidiLoopbackManager.RemoveTransientLoopback(new MidiLoopbackRemovalConfig(association));
    if (!removal.Success) throw new InvalidOperationException("Could not remove the MIDI port: " + removal.ErrorMessage);
}

static class Winmm
{
    internal static bool Find(bool input, string name)
    {
        var count = input ? midiInGetNumDevs() : midiOutGetNumDevs();
        for (uint i = 0; i < count; i++)
        {
            var caps = new byte[256];
            if ((input ? midiInGetDevCapsW(i, caps, 256) : midiOutGetDevCapsW(i, caps, 256)) != 0) continue;
            var text = System.Text.Encoding.Unicode.GetString(caps, 8, 64).TrimEnd('\0');
            if (text == name || (text.StartsWith(name + " ") && int.TryParse(text[(name.Length + 1)..], out _))) return true;
        }
        return false;
    }

    [DllImport("winmm.dll")] private static extern uint midiInGetNumDevs();
    [DllImport("winmm.dll")] private static extern uint midiOutGetNumDevs();
    [DllImport("winmm.dll")] private static extern uint midiInGetDevCapsW(nuint id, byte[] caps, uint size);
    [DllImport("winmm.dll")] private static extern uint midiOutGetDevCapsW(nuint id, byte[] caps, uint size);
}
