use super::HtmlRuntimeError;
use std::cell::Cell;
use std::rc::Rc;
use std::sync::mpsc;
use std::thread::{self, JoinHandle};

type Job = Box<dyn FnOnce() + Send>;

#[derive(Default)]
pub(super) struct Batch {
    idle: Cell<Option<Worker>>,
}

pub(super) enum Timer {
    Single(JoinOnDrop),
    Leased(Rc<Batch>, Worker),
}

impl Timer {
    pub(super) fn start(batch: Option<Rc<Batch>>, job: impl FnOnce() + Send + 'static) -> Self {
        let Some(batch) = batch else {
            return Self::Single(JoinOnDrop::start(job));
        };
        // 実行中の監視は貸し出さない。入れ子で外側の終了を待つと相互に停止する。
        let worker = batch.idle.take().unwrap_or_else(Worker::new);
        match worker.jobs.send(Box::new(job)) {
            Ok(()) => Self::Leased(batch, worker),
            Err(mpsc::SendError(pending)) => Self::Single(JoinOnDrop::start(pending)),
        }
    }

    pub(super) fn finish(self) -> Result<(), HtmlRuntimeError> {
        match self {
            Self::Single(handle) => handle.finish(),
            Self::Leased(batch, worker) => {
                worker
                    .completed
                    .recv()
                    .map_err(|_| HtmlRuntimeError::ExecutionTimeout)?;
                batch.idle.set(Some(worker));
                Ok(())
            }
        }
    }
}

pub(super) struct Worker {
    // フィールドの破棄順で受信ループを閉じてから終了を待つ。
    jobs: mpsc::Sender<Job>,
    completed: mpsc::Receiver<()>,
    _join: JoinOnDrop,
}

impl Worker {
    fn new() -> Self {
        let (jobs, waiting) = mpsc::channel::<Job>();
        let (done, completed) = mpsc::channel();
        let handle = JoinOnDrop::start(move || {
            for job in waiting {
                job();
                let _ = done.send(());
            }
        });
        Self {
            jobs,
            completed,
            _join: handle,
        }
    }
}

pub(super) struct JoinOnDrop(Option<JoinHandle<()>>);

impl JoinOnDrop {
    fn start(job: impl FnOnce() + Send + 'static) -> Self {
        Self(Some(thread::spawn(job)))
    }

    fn finish(mut self) -> Result<(), HtmlRuntimeError> {
        self.0
            .take()
            .ok_or(HtmlRuntimeError::ExecutionTimeout)?
            .join()
            .map_err(|_| HtmlRuntimeError::ExecutionTimeout)
    }
}

impl Drop for JoinOnDrop {
    fn drop(&mut self) {
        if let Some(handle) = self.0.take() {
            let _ = handle.join();
        }
    }
}

#[cfg(test)]
#[test]
fn missing_watchdog_handle_cannot_report_success() {
    assert!(matches!(
        JoinOnDrop(None).finish(),
        Err(HtmlRuntimeError::ExecutionTimeout)
    ));
}

#[cfg(test)]
#[test]
fn watchdog_runs_once_with_or_without_a_usable_worker() {
    let broken = Rc::new(Batch::default());
    let mut worker = Worker::new();
    let (disconnected, receiver) = mpsc::channel();
    drop(receiver);
    worker.jobs = disconnected;
    broken.idle.set(Some(worker));
    let healthy = Rc::new(Batch::default());
    for (batch, leased) in [
        (None, false),
        (Some(healthy.clone()), true),
        (Some(healthy), true),
        (Some(broken), false),
    ] {
        let (started, check) = mpsc::channel();
        let timer = Timer::start(batch, move || {
            let _ = started.send(());
        });
        assert_eq!(matches!(timer, Timer::Leased(..)), leased);
        assert_eq!(timer.finish(), Ok(()));
        assert_eq!(check.try_recv(), Ok(()));
        assert!(check.try_recv().is_err());
    }
}
