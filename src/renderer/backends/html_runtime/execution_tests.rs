use super::{Batch, ExecutionBudget, HtmlRuntimeError, Timer, wait_for_timeout};
use std::rc::Rc;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, mpsc};
use std::time::Duration;

fn record_termination(terminated: Arc<AtomicBool>) -> impl Fn() + Send + 'static {
    move || terminated.store(true, Ordering::SeqCst)
}

#[test]
fn watchdog_thread_failure_returns_execution_timeout() {
    let (completion, receiver) = mpsc::channel();
    let budget = ExecutionBudget {
        completion,
        timed_out: Arc::new(AtomicBool::new(false)),
        timer: Timer::start(None, move || {
            let _ = receiver.recv();
            std::panic::resume_unwind(Box::new("watchdog failure"));
        }),
    };

    assert!(matches!(
        budget.finish(),
        Err(HtmlRuntimeError::ExecutionTimeout)
    ));
}

#[test]
fn cancelled_owner_releases_watchdog_without_terminating_execution() {
    let (owner, receiver) = mpsc::channel();
    drop(owner);
    let timed_out = Arc::new(AtomicBool::new(false));
    let did_terminate = Arc::new(AtomicBool::new(false));

    wait_for_timeout(
        receiver,
        Arc::new(AtomicBool::new(false)),
        Arc::clone(&timed_out),
        Duration::from_millis(5),
        Duration::from_millis(5),
        record_termination(Arc::clone(&did_terminate)),
    );

    assert!(!timed_out.load(Ordering::SeqCst));
    assert!(!did_terminate.load(Ordering::SeqCst));
}

#[test]
fn host_io_pause_has_a_separate_finite_budget() {
    let active = Arc::new(AtomicBool::new(true));
    let timed_out = Arc::new(AtomicBool::new(false));
    let did_terminate = Arc::new(AtomicBool::new(false));
    let (_completion, receiver) = mpsc::channel();

    wait_for_timeout(
        receiver,
        active,
        Arc::clone(&timed_out),
        Duration::from_secs(1),
        Duration::from_millis(20),
        record_termination(Arc::clone(&did_terminate)),
    );

    assert!(timed_out.load(Ordering::SeqCst));
    assert!(did_terminate.load(Ordering::SeqCst));
}

#[test]
fn nested_watchdog_cannot_block_on_outer_but_sequential_reuses_thread() -> Result<(), String> {
    let batch = Rc::new(Batch::default());
    let (tx, rx) = mpsc::channel();
    let outer_tx = tx.clone();
    let outer = Timer::start(Some(batch.clone()), move || {
        let _ = outer_tx.send(std::thread::current().id());
    });
    let outer_id = rx.recv().map_err(|e| e.to_string())?;
    for _ in 0..2 {
        let sender = tx.clone();
        let timer = Timer::start(Some(batch.clone()), move || {
            let _ = sender.send(std::thread::current().id());
        });
        timer.finish().map_err(|e| e.to_string())?;
    }
    let second_id = rx.recv().map_err(|e| e.to_string())?;
    assert_ne!(outer_id, second_id);
    assert_eq!(second_id, rx.recv().map_err(|e| e.to_string())?);
    outer.finish().map_err(|e| e.to_string())
}

#[test]
fn failed_monitor_is_not_returned_to_the_batch() -> Result<(), String> {
    let batch = Rc::new(Batch::default());
    let broken = Timer::start(Some(batch.clone()), || {
        std::panic::resume_unwind(Box::new("watchdog failure"));
    });
    assert!(matches!(
        broken.finish(),
        Err(HtmlRuntimeError::ExecutionTimeout)
    ));
    let timed_out = Arc::new(AtomicBool::new(false));
    let terminated = Arc::new(AtomicBool::new(false));
    let (_owner, receiver) = mpsc::channel();
    let marker = timed_out.clone();
    let terminate = record_termination(terminated.clone());
    Timer::start(Some(batch), move || {
        wait_for_timeout(
            receiver,
            Arc::new(AtomicBool::new(false)),
            marker,
            Duration::ZERO,
            Duration::from_secs(2),
            terminate,
        );
    })
    .finish()
    .map_err(|e| e.to_string())?;
    assert!(timed_out.load(Ordering::SeqCst));
    assert!(terminated.load(Ordering::SeqCst));
    Ok(())
}

#[test]
fn dropping_a_budget_waits_for_shutdown_even_without_finish() {
    for batch in [None, Some(Rc::new(Batch::default()))] {
        let (completion, receiver) = mpsc::channel();
        let (exited, check) = mpsc::channel();
        let budget = ExecutionBudget {
            completion,
            timed_out: Arc::new(AtomicBool::new(false)),
            timer: Timer::start(batch, move || {
                assert!(receiver.recv().is_err());
                let _ = exited.send(());
            }),
        };
        drop(budget);
        assert_eq!(check.try_recv(), Ok(()));
    }
}

#[test]
fn isolate_releases_the_batch_at_the_end_of_initialization() -> Result<(), String> {
    use crate::private_v8 as v8;
    katana_js_runtime::JsRuntime::initialize();
    let mut isolate = v8::Isolate::new(Default::default());
    let guard = super::initialization_watchdog(&mut isolate);
    v8::scope!(let handle_scope, &mut isolate);
    let context = v8::Context::new(handle_scope, Default::default());
    let context_scope = &mut v8::ContextScope::new(handle_scope, context);
    v8::tc_scope!(let scope, &mut **context_scope);
    for _ in 0..2 {
        let budget = ExecutionBudget::start(scope);
        assert!(matches!(budget.timer, Timer::Leased(..)));
        budget.finish().map_err(|e| e.to_string())?;
    }
    drop(guard);
    let budget = ExecutionBudget::start(scope);
    assert!(!matches!(budget.timer, Timer::Leased(..)));
    budget.finish().map_err(|e| e.to_string())
}
