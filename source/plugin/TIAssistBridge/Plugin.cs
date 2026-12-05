using System;
using System.Collections.Concurrent;
using System.Net;
using System.Text;
using System.Threading;
using BepInEx;
using BepInEx.Logging;
using Newtonsoft.Json;
using UnityEngine;

namespace TIAssistBridge
{
    /// Loopback HTTP bridge for the Terra Invicta assistant.
    /// Phase 1: read-only. Every request is queued and answered on the Unity
    /// main thread, because game state may only be touched from there.
    [BepInPlugin("tiassist.bridge", "TIAssist Bridge", "0.11.0")]
    public class Plugin : BaseUnityPlugin
    {
        internal static ManualLogSource Log;
        const string Prefix = "http://127.0.0.1:8100/";

        HttpListener listener;
        Thread acceptThread;
        readonly ConcurrentQueue<HttpListenerContext> pending = new ConcurrentQueue<HttpListenerContext>();
        Router router;

        void Awake()
        {
            Log = Logger;
            router = new Router();
            try
            {
                listener = new HttpListener();
                listener.Prefixes.Add(Prefix);
                listener.Start();
                acceptThread = new Thread(AcceptLoop) { IsBackground = true, Name = "tiassist-http" };
                acceptThread.Start();
                Log.LogInfo($"TIAssist Bridge listening on {Prefix}");
            }
            catch (Exception e)
            {
                Log.LogError($"TIAssist Bridge failed to start listener: {e}");
            }
        }

        void AcceptLoop()
        {
            while (listener != null && listener.IsListening)
            {
                try { pending.Enqueue(listener.GetContext()); }
                catch (HttpListenerException) { break; }
                catch (ObjectDisposedException) { break; }
                catch (Exception e) { Log.LogWarning($"accept: {e.Message}"); }
            }
        }

        // Main thread. Drain everything that arrived since last frame.
        void Update()
        {
            while (pending.TryDequeue(out var ctx))
            {
                object body; int status = 200;
                try { body = router.Handle(ctx.Request); }
                catch (RouteError re) { status = re.Status; body = new { error = re.Message }; }
                catch (Exception e) { status = 500; body = new { error = e.GetType().Name, detail = e.Message }; Log.LogError(e); }
                Respond(ctx, status, body);
            }
        }

        static void Respond(HttpListenerContext ctx, int status, object body)
        {
            try
            {
                var bytes = Encoding.UTF8.GetBytes(JsonConvert.SerializeObject(body, Formatting.Indented));
                ctx.Response.StatusCode = status;
                ctx.Response.ContentType = "application/json; charset=utf-8";
                ctx.Response.ContentLength64 = bytes.Length;
                ctx.Response.OutputStream.Write(bytes, 0, bytes.Length);
            }
            catch (Exception e) { Log.LogWarning($"respond: {e.Message}"); }
            finally { try { ctx.Response.Close(); } catch { } }
        }

        void OnDestroy()
        {
            try { listener?.Stop(); listener?.Close(); } catch { }
        }
    }

    class RouteError : Exception
    {
        public int Status;
        public RouteError(int status, string msg) : base(msg) { Status = status; }
    }
}
